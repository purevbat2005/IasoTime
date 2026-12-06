-- IasoTime — Supabase schema
-- Run once in Supabase: Dashboard → SQL Editor → New query → paste → Run.
--
-- Security model: the Streamlit app talks to Supabase only from the server,
-- with the service_role key kept in Streamlit secrets. RLS is enabled on every
-- table with NO policies, so the public anon key cannot read or write anything.
-- Role checks (admin vs employee) are enforced inside the app.

create extension if not exists "pgcrypto";

-- Branches (Zuunnast salbaruud + back office) -------------------------------
create table if not exists public.branches (
    id          uuid primary key default gen_random_uuid(),
    name        text not null,
    address     text,
    lat         double precision not null,
    lng         double precision not null,
    radius_m    integer not null default 100 check (radius_m between 10 and 5000),
    active      boolean not null default true,
    created_at  timestamptz not null default now()
);

-- Employees ("Palomo profiles", reusable by future programs) ----------------
create table if not exists public.employees (
    id                       uuid primary key default gen_random_uuid(),
    auth_user_id             uuid unique references auth.users(id) on delete set null,
    login                    text unique not null,          -- phone number or e-mail used to sign in
    full_name                text not null,
    last_name                text,
    register_no              text unique,                   -- Mongolian register number (РД)
    phone                    text,
    email                    text,
    position                 text,                          -- e.g. Эм зүйч, Нягтлан
    role                     text not null default 'employee' check (role in ('admin', 'employee')),
    branch_id                uuid references public.branches(id) on delete set null,
    birth_date               date,
    hire_date                date,
    address                  text,
    emergency_contact_name   text,
    emergency_contact_phone  text,
    emergency_contact_rel    text,
    note                     text,
    active                   boolean not null default true,
    created_at               timestamptz not null default now()
);
create index if not exists employees_branch_idx on public.employees(branch_id);

-- Monthly schedule (HR calendar) --------------------------------------------
create table if not exists public.shifts (
    id           uuid primary key default gen_random_uuid(),
    employee_id  uuid not null references public.employees(id) on delete cascade,
    branch_id    uuid references public.branches(id) on delete set null,
    work_date    date not null,
    kind         text not null default 'work'
                 check (kind in ('work', 'day_off', 'vacation', 'sick', 'holiday', 'leave')),
    start_time   time,          -- local Ulaanbaatar time, only for kind = 'work'
    end_time     time,
    note         text,
    created_at   timestamptz not null default now(),
    unique (employee_id, work_date)
);
create index if not exists shifts_date_idx on public.shifts(work_date);

-- Clock in / out ----------------------------------------------------------------
create table if not exists public.time_entries (
    id              uuid primary key default gen_random_uuid(),
    employee_id     uuid not null references public.employees(id) on delete cascade,
    branch_id       uuid references public.branches(id) on delete set null,
    work_date       date not null,            -- local date of clock-in
    clock_in        timestamptz not null,
    clock_out       timestamptz,
    in_lat          double precision,
    in_lng          double precision,
    in_distance_m   integer,
    out_lat         double precision,
    out_lng         double precision,
    out_distance_m  integer,
    source          text not null default 'gps' check (source in ('gps', 'request', 'admin')),
    created_at      timestamptz not null default now()
);
create index if not exists time_entries_emp_date_idx on public.time_entries(employee_id, work_date);

-- Breaks ------------------------------------------------------------------------
create table if not exists public.breaks (
    id             uuid primary key default gen_random_uuid(),
    entry_id       uuid not null references public.time_entries(id) on delete cascade,
    employee_id    uuid not null references public.employees(id) on delete cascade,
    break_start    timestamptz not null,
    break_end      timestamptz,
    created_at     timestamptz not null default now()
);
create index if not exists breaks_entry_idx on public.breaks(entry_id);

-- Requests (missed clock-in/out, overtime, break) ---------------------------------
create table if not exists public.time_requests (
    id               uuid primary key default gen_random_uuid(),
    employee_id      uuid not null references public.employees(id) on delete cascade,
    type             text not null check (type in ('missed_in', 'missed_out', 'overtime', 'break')),
    work_date        date not null,
    requested_start  timestamptz,
    requested_end    timestamptz,
    reason           text,
    status           text not null default 'pending' check (status in ('pending', 'approved', 'declined')),
    reviewed_by      uuid references public.employees(id) on delete set null,
    reviewed_at      timestamptz,
    review_note      text,
    created_at       timestamptz not null default now()
);
create index if not exists time_requests_status_idx on public.time_requests(status);

-- Lock everything down: no policies = no access through the anon key. --------
alter table public.branches       enable row level security;
alter table public.employees      enable row level security;
alter table public.shifts         enable row level security;
alter table public.time_entries   enable row level security;
alter table public.breaks         enable row level security;
alter table public.time_requests  enable row level security;
