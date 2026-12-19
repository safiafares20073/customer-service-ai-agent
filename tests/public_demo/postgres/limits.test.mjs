// Local embedded PostgreSQL only: no cloud services, credentials or network APIs.
// PGlite serializes one connection. Hosted multi-connection contention testing is
// still required; Promise.all below is NOT a distributed concurrency benchmark.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import test from 'node:test';
import { PGlite } from '@electric-sql/pglite';

const sql = await readFile(new URL('../../../deployment/supabase-demo-limits.sql', import.meta.url), 'utf8');

async function fixture(t) {
  const db = new PGlite();
  t.after(() => db.close());
  await db.exec('create role anon; create role authenticated; create role service_role bypassrls;');
  await db.exec(sql);
  const { rows } = await db.query('select ledger_id from demo_limits_private.ledger');
  const id = rows[0].ledger_id;
  async function reserve({ session = 's'.repeat(43), daily = 100, limit = 20,
                           ledger = id, request = randomUUID() } = {}) {
    const result = await db.query(
      'select public.reserve_demo_request($1, $2, $3, $4, $5) as result',
      [ledger, session, request, daily, limit]);
    return result.rows[0].result;
  }
  return { db, reserve, id };
}

test('100 shared reservations, new sessions cannot reset the daily counter', async t => {
  const { db, reserve } = await fixture(t);
  for (let i = 0; i < 100; i++) {
    assert.equal((await reserve({ session: `visitor_${i}`.padEnd(43, '_') })).outcome, 'reserved');
  }
  assert.equal((await reserve({ session: 'fresh_browser'.padEnd(43, '_') })).outcome, 'daily');
  assert.equal((await db.query('select requests from demo_limits_private.ledger')).rows[0].requests, 100);
});

test('lower caps, 20/session, expiry and queued requests', async t => {
  const { db, reserve } = await fixture(t);
  const replies = await Promise.all(Array.from({ length: 8 }, (_, i) =>
    reserve({ daily: 3, session: `session_${i}`.padEnd(43, '_') })));
  assert.equal(replies.filter(r => r.outcome === 'reserved').length, 3);
  assert.equal(replies.filter(r => r.outcome === 'daily').length, 5);
  for (let i = 0; i < 20; i++) assert.equal((await reserve()).outcome, 'reserved');
  assert.equal((await reserve()).outcome, 'session');
  await db.exec("update demo_limits_private.sessions set expires_at = now() - interval '1 minute'");
  assert.equal((await reserve({ session: 'session_0'.padEnd(43, '_') })).outcome, 'session');
});

test('server UTC rollover; backwards date fails closed', async t => {
  const { db, reserve } = await fixture(t);
  await reserve();
  await db.exec("update demo_limits_private.ledger set utc_day = utc_day - 1, requests = 100");
  assert.equal((await reserve()).outcome, 'reserved');
  assert.equal((await db.query('select requests from demo_limits_private.ledger')).rows[0].requests, 1);
  await db.exec("update demo_limits_private.ledger set utc_day = utc_day + 1");
  await assert.rejects(reserve(), /clock mismatch/);
});

test('no higher/null caps, wrong binding, missing row or replay can grant a request', async t => {
  const { db, reserve } = await fixture(t);
  for (const args of [{ daily: 101 }, { limit: 21 }, { daily: 0 }, { daily: null },
                      { session: 'bad' }, { ledger: randomUUID() }]) {
    await assert.rejects(reserve(args));
  }
  const request = randomUUID();
  await reserve({ request });
  await assert.rejects(reserve({ request }), /replay/);
  await assert.rejects(db.exec(sql));
  await db.exec('rollback');
  assert.equal((await db.query('select requests from demo_limits_private.ledger')).rows[0].requests, 1);
  await db.exec('delete from demo_limits_private.ledger');
  await assert.rejects(reserve());
  assert.equal((await db.query('select count(*) as n from demo_limits_private.ledger')).rows[0].n, 0);
});

test('anonymous/authenticated denied; server can only invoke the protected RPC', async t => {
  const { db, id } = await fixture(t);
  for (const role of ['anon', 'authenticated']) {
    await db.exec(`set role ${role}`);
    await assert.rejects(db.query('select public.reserve_demo_request($1,$2,$3,100,20)',
      [id, 's'.repeat(43), randomUUID()]), /permission denied/);
    await db.exec('reset role');
  }
  await db.exec('set role service_role');
  const reply = await db.query('select public.reserve_demo_request($1,$2,$3,100,20) as result',
    [id, 's'.repeat(43), randomUUID()]);
  assert.equal(reply.rows[0].result.outcome, 'reserved');
  await assert.rejects(db.exec('update demo_limits_private.ledger set requests=0'), /permission denied/);
  await assert.rejects(db.exec('truncate demo_limits_private.ledger'), /permission denied/);
  await db.exec('reset role');
});

test('tables are durable/logged and a failed transaction cannot partially reserve', async t => {
  const { db, reserve } = await fixture(t);
  const persistence = await db.query(`select bool_and(c.relpersistence = 'p') as logged
    from pg_class c join pg_namespace n on n.oid = c.relnamespace
    where n.nspname = 'demo_limits_private' and c.relkind = 'r'`);
  assert.equal(persistence.rows[0].logged, true);
  await db.exec(`create function demo_limits_private.reject_fixture() returns trigger
    language plpgsql as $$ begin raise exception 'fixture write failure'; end $$;
    create trigger reject_fixture before insert on demo_limits_private.reservations
    for each row execute function demo_limits_private.reject_fixture();`);
  await assert.rejects(reserve(), /fixture write failure/);
  assert.equal((await db.query('select requests from demo_limits_private.ledger')).rows[0].requests, 0);
  assert.equal((await db.query('select count(*) as n from demo_limits_private.sessions')).rows[0].n, 0);
});
