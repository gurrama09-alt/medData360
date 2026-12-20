-- MedData360 Supabase PostgreSQL Schema & Storage Setup
-- Run this script in your Supabase Project -> SQL Editor

-- 1. Privacy & Anonymisation Datasets
create table if not exists public.meddata_datasets (
    dataset_id text primary key,
    filename text not null,
    format text not null,
    row_count integer not null default 0,
    classifications jsonb not null default '{}'::jsonb,
    last_result jsonb,
    storage_path text,
    anonymised_storage_path text,
    is_synthetic_sample boolean not null default false,
    created_at timestamptz not null default now()
);

-- 2. Clinical Interpretation Analyses
create table if not exists public.meddata_clinical_analyses (
    analysis_id text primary key,
    input_preview text,
    entities jsonb not null default '[]'::jsonb,
    assertion_counts jsonb not null default '{}'::jsonb,
    structured_form jsonb not null default '{}'::jsonb,
    explanations jsonb,
    processing_duration_ms double precision not null default 0,
    created_at timestamptz not null default now()
);

-- 3. Medical Image Integration & AI Readiness Inventory
create table if not exists public.meddata_integration_images (
    image_id text primary key,
    filename text not null,
    storage_ref text not null,
    supabase_storage_path text,
    label text not null default 'Unlabelled',
    snomed_code text default '',
    icd_o_code text default '',
    width integer not null default 0,
    height integer not null default 0,
    format text not null default 'PNG',
    color_mode text not null default 'RGB',
    file_size_bytes bigint not null default 0,
    is_corrupted boolean not null default false,
    sha256 text,
    phash text,
    duplicate_group_id text,
    standardised boolean not null default false,
    created_at timestamptz not null default now()
);

-- 4. Platform Activity Log
create table if not exists public.meddata_activities (
    id text primary key,
    module text not null,
    action text not null,
    detail text not null,
    duration_ms double precision not null default 0,
    created_at timestamptz not null default now()
);

-- 5. Enable Row Level Security (backend uses service_role key)
alter table public.meddata_datasets enable row level security;
alter table public.meddata_clinical_analyses enable row level security;
alter table public.meddata_integration_images enable row level security;
alter table public.meddata_activities enable row level security;

-- Allow authenticated users to read their workspace analytics if queried directly
create policy "Allow authenticated read on datasets"
    on public.meddata_datasets for select
    to authenticated using (true);

create policy "Allow authenticated read on clinical_analyses"
    on public.meddata_clinical_analyses for select
    to authenticated using (true);

create policy "Allow authenticated read on integration_images"
    on public.meddata_integration_images for select
    to authenticated using (true);

create policy "Allow authenticated read on activities"
    on public.meddata_activities for select
    to authenticated using (true);

-- 6. Storage Bucket for uploaded datasets and medical images
insert into storage.buckets (id, name, public)
values ('meddata360-files', 'meddata360-files', false)
on conflict (id) do nothing;
