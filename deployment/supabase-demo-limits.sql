-- OPERATOR ONLY, once, in a NEW dedicated Supabase Free project's SQL Editor.
-- Do not run against production or an existing ledger. No keys belong here.
-- This deliberately fails if already initialized; never DROP/reset to rerun it.
begin;

create schema demo_limits_private;
revoke all on schema demo_limits_private from public, anon, authenticated, service_role;

-- LOGGED tables (the default), never UNLOGGED/TEMP/cache tables.
create table demo_limits_private.ledger (
    singleton integer primary key check (singleton = 1),
    ledger_id uuid not null unique default gen_random_uuid(),
    utc_day date not null,
    requests integer not null check (requests between 0 and 100)
);
insert into demo_limits_private.ledger (singleton, utc_day, requests)
values (1, (clock_timestamp() at time zone 'UTC')::date, 0);

create table demo_limits_private.sessions (
    session_id text primary key,
    requests integer not null check (requests between 0 and 20),
    expires_at timestamptz not null
);
create table demo_limits_private.reservations (
    request_id uuid primary key,
    session_id text not null,
    utc_day date not null
);
alter table demo_limits_private.ledger enable row level security;
alter table demo_limits_private.sessions enable row level security;
alter table demo_limits_private.reservations enable row level security;
revoke all on all tables in schema demo_limits_private
    from public, anon, authenticated, service_role;

create function public.reserve_demo_request(
    p_ledger_id uuid,
    p_session_id text,
    p_request_id uuid,
    p_daily_limit integer,
    p_session_limit integer
) returns jsonb
language plpgsql
security definer
set search_path = ''
set lock_timeout = '3s'
as $$
declare
    v_ledger demo_limits_private.ledger%rowtype;
    v_session demo_limits_private.sessions%rowtype;
    v_now timestamptz;
    v_day date;
    v_total integer;
    v_outcome text;
begin
    if p_ledger_id is null or p_request_id is null or p_session_id is null
       or p_session_id !~ '^[A-Za-z0-9_-]{32,128}$'
       or p_daily_limit is null or p_daily_limit not between 1 and 100
       or p_session_limit is null or p_session_limit not between 1 and 20 then
        raise exception 'Invalid demo reservation';
    end if;

    -- The global row serializes ALL sessions. No separate HTTP read/increment.
    select * into strict v_ledger from demo_limits_private.ledger
        where singleton = 1 for update;
    if v_ledger.ledger_id <> p_ledger_id then
        raise exception 'Demo ledger mismatch';
    end if;
    v_now := clock_timestamp(); -- server time AFTER acquiring the lock
    v_day := (v_now at time zone 'UTC')::date;
    if v_day < v_ledger.utc_day then
        raise exception 'Demo clock mismatch';
    end if;
    -- A replay must NOT return a reusable paid authorization.
    if exists (select 1 from demo_limits_private.reservations
               where request_id = p_request_id) then
        raise exception 'Demo reservation replay';
    end if;
    v_total := case when v_day = v_ledger.utc_day then v_ledger.requests else 0 end;
    select * into v_session from demo_limits_private.sessions
        where session_id = p_session_id;

    if v_total >= p_daily_limit then
        v_outcome := 'daily';
    elsif v_session.session_id is not null
          and (v_session.requests >= p_session_limit or v_now >= v_session.expires_at) then
        v_outcome := 'session';
    else
        insert into demo_limits_private.sessions (session_id, requests, expires_at)
            values (p_session_id, 1, v_now + interval '15 minutes')
            on conflict (session_id) do update
            set requests = demo_limits_private.sessions.requests + 1;
        insert into demo_limits_private.reservations values (p_request_id, p_session_id, v_day);
        update demo_limits_private.ledger set utc_day = v_day, requests = v_total + 1
            where singleton = 1;
        -- Only bounded metadata is retained; NEVER delete/reset the global row.
        delete from demo_limits_private.reservations where utc_day < v_day - 2;
        delete from demo_limits_private.sessions where expires_at < v_now - interval '7 days';
        v_outcome := 'reserved';
    end if;
    return jsonb_build_object(
        'version', 1, 'ledger_id', p_ledger_id,
        'request_id', p_request_id, 'outcome', v_outcome
    );
end;
$$;

-- The server secret maps to service_role. It gets only this RPC, not direct
-- table access. Neither RLS alone nor an empty search_path protects function access.
revoke all on function public.reserve_demo_request(uuid, text, uuid, integer, integer)
    from public, anon, authenticated, service_role;
grant execute on function public.reserve_demo_request(uuid, text, uuid, integer, integer)
    to service_role;
notify pgrst, 'reload schema';
commit;

-- Copy ONLY this nonsecret ID into PUBLIC_DEMO_LEDGER_ID in Render settings.
-- Keep OPENAI_API_KEY and SUPABASE_SECRET_KEY exclusively in hosting secrets.
select ledger_id from demo_limits_private.ledger where singleton = 1;
