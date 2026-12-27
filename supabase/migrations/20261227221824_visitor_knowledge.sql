begin;

create schema if not exists extensions;
create extension if not exists vector with schema extensions;
create schema medinexus;
revoke all on schema medinexus from public, anon, authenticated;

create table medinexus.hospitals (
    id uuid primary key default gen_random_uuid(),
    slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    name text not null check (length(btrim(name)) > 0)
);

create table medinexus.hospital_admins (
    user_id uuid not null references auth.users(id) on delete cascade,
    tenant_id uuid not null references medinexus.hospitals(id),
    primary key (user_id, tenant_id)
);

create table medinexus.documents (
    tenant_id uuid not null references medinexus.hospitals(id),
    id uuid not null default gen_random_uuid(),
    title text not null check (length(btrim(title)) > 0),
    primary key (tenant_id, id)
);

create table medinexus.document_versions (
    tenant_id uuid not null,
    document_id uuid not null,
    id uuid not null default gen_random_uuid(),
    version_number integer not null check (version_number > 0),
    sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
    expires_at timestamptz not null,
    published_at timestamptz,
    primary key (tenant_id, document_id, id),
    unique (tenant_id, document_id, version_number),
    foreign key (tenant_id, document_id) references medinexus.documents(tenant_id, id),
    check (published_at is null or published_at < expires_at)
);

create unique index one_published_document_version
    on medinexus.document_versions (tenant_id, document_id)
    where published_at is not null;

create table medinexus.document_chunks (
    tenant_id uuid not null,
    document_id uuid not null,
    version_id uuid not null,
    ordinal integer not null check (ordinal >= 0),
    page_number integer check (page_number > 0),
    heading text not null,
    body text not null check (length(btrim(body)) > 0),
    embedding extensions.vector(384),
    primary key (tenant_id, document_id, version_id, ordinal),
    foreign key (tenant_id, document_id, version_id)
        references medinexus.document_versions(tenant_id, document_id, id)
);

alter table medinexus.hospitals enable row level security;
alter table medinexus.hospital_admins enable row level security;
alter table medinexus.documents enable row level security;
alter table medinexus.document_versions enable row level security;
alter table medinexus.document_chunks enable row level security;

revoke all on all tables in schema medinexus from public, anon, authenticated;
grant usage on schema medinexus to authenticated;
grant select on all tables in schema medinexus to authenticated;

create policy read_own_membership on medinexus.hospital_admins
    for select to authenticated using (user_id = (select auth.uid()));

create policy read_assigned_hospitals on medinexus.hospitals
    for select to authenticated using (
        id in (select tenant_id from medinexus.hospital_admins)
    );

create policy read_assigned_documents on medinexus.documents
    for select to authenticated using (
        tenant_id in (select tenant_id from medinexus.hospital_admins)
    );

create policy read_assigned_versions on medinexus.document_versions
    for select to authenticated using (
        tenant_id in (select tenant_id from medinexus.hospital_admins)
    );

create policy read_assigned_chunks on medinexus.document_chunks
    for select to authenticated using (
        tenant_id in (select tenant_id from medinexus.hospital_admins)
    );

commit;
