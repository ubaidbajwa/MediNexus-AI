begin;

-- Dedicated fixture tenants. The serving function constrains both slug and ID.
insert into medinexus.hospitals (id, slug, name) values
    ('6f37f685-0cce-4595-9d7e-760c99f474a1', 'cedar-pilot', 'Fictional Cedar Hospital'),
    ('6f37f685-0cce-4595-9d7e-760c99f474a2', 'maple-pilot', 'Fictional Maple Hospital');

insert into medinexus.documents (tenant_id, id, title) values
    ('6f37f685-0cce-4595-9d7e-760c99f474a1', '6f37f685-0cce-4595-9d7e-760c99f474b1', 'Cedar Pilot Notice'),
    ('6f37f685-0cce-4595-9d7e-760c99f474a2', '6f37f685-0cce-4595-9d7e-760c99f474b2', 'Maple Pilot Notice');

insert into medinexus.document_versions
    (tenant_id, document_id, id, version_number, sha256, expires_at, published_at)
select tenant_id, id, id, 1, fixture_sha256, now() + interval '30 days', now()
from medinexus.documents join (values
    ('6f37f685-0cce-4595-9d7e-760c99f474b1'::uuid, '9c0686f175b3fa2a1f8caadb335a246009d0a1670ccc6d113da00ea410bbd294'),
    ('6f37f685-0cce-4595-9d7e-760c99f474b2'::uuid, 'c84a7d19ee45f2f6bcc00544470a2994f0f912602a2e36a61735dc533cb62d31')
) as fixture(document_id, fixture_sha256) on id = fixture.document_id;

with fixture(ordinal, document_id, page_number, heading, body, concepts) as (values
    (0, '6f37f685-0cce-4595-9d7e-760c99f474b1'::uuid, 2, 'Help desk location',
     'The help desk is by the west entrance.', array['help','desk','location']),
    (0, '6f37f685-0cce-4595-9d7e-760c99f474b2'::uuid, null, 'Help desk location',
     'The help desk is opposite the east lobby.', array['help','desk','location']),
    (1, '6f37f685-0cce-4595-9d7e-760c99f474b2'::uuid, null, 'Appointment desk',
     'The appointment desk is on the first floor. || Appointment desk pehli manzil par hai.',
     array['appointment','desk'])
)
insert into medinexus.document_chunks
    (tenant_id, document_id, version_id, ordinal, page_number, heading, body, embedding)
select d.tenant_id, d.id, d.id, f.ordinal, f.page_number, f.heading, f.body,
       array(select (select count(*)::real from unnest(f.concepts) as concept(value)
                     cross join lateral (select sha256(convert_to(concept.value, 'UTF8')) as hash) as digest
                     where (get_byte(digest.hash, 0) * 256 + get_byte(digest.hash, 1)) % 384 = bin)
             from generate_series(0, 383) as bin)::extensions.vector(384)
from fixture f join medinexus.documents d on d.id = f.document_id;

grant usage on schema medinexus to service_role;
grant select on medinexus.hospitals, medinexus.documents,
    medinexus.document_versions, medinexus.document_chunks to service_role;

create function public.medinexus_pilot_search(pilot_tenant text, query_vector extensions.vector)
returns table (title text, heading text, body text, page_number integer)
language sql stable security invoker set search_path = '' as $$
    select d.title, c.heading, c.body, c.page_number
    from medinexus.hospitals h
    join medinexus.documents d on d.tenant_id = h.id
    join medinexus.document_versions v on v.tenant_id = h.id and v.document_id = d.id
    join medinexus.document_chunks c
      on c.tenant_id = h.id and c.document_id = d.id and c.version_id = v.id
    where h.id = case pilot_tenant
          when 'cedar' then '6f37f685-0cce-4595-9d7e-760c99f474a1'::uuid
          when 'maple' then '6f37f685-0cce-4595-9d7e-760c99f474a2'::uuid
      end
      and h.slug = pilot_tenant || '-pilot'
      and v.published_at <= now() and v.expires_at > now()
      and c.embedding is not null
    order by c.embedding operator(extensions.<=>) query_vector, d.id, c.ordinal
    limit 8
$$;

revoke all on function public.medinexus_pilot_search(text, extensions.vector)
    from public, anon, authenticated;
grant execute on function public.medinexus_pilot_search(text, extensions.vector) to service_role;

commit;
