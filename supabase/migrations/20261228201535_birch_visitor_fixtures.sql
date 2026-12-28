begin;

insert into medinexus.hospitals (id, slug, name) values
    ('6f37f685-0cce-4595-9d7e-760c99f474a3', 'birch-pilot', 'Fictional Birch Hospital');

insert into medinexus.documents (tenant_id, id, title) values
    ('6f37f685-0cce-4595-9d7e-760c99f474a3', '6f37f685-0cce-4595-9d7e-760c99f474b4', 'Birch Visitor Notice'),
    ('6f37f685-0cce-4595-9d7e-760c99f474a3', '6f37f685-0cce-4595-9d7e-760c99f474b5', 'Birch Archived Notice');

-- Source hashes are the frozen UTF-8/LF notice files in evaluations/fixtures.
insert into medinexus.document_versions
    (tenant_id, document_id, id, version_number, sha256, expires_at, published_at)
values
    ('6f37f685-0cce-4595-9d7e-760c99f474a3', '6f37f685-0cce-4595-9d7e-760c99f474b4',
     '6f37f685-0cce-4595-9d7e-760c99f474b4', 1,
     'e80008c791b054a7868cc64e5bf85ead4d3acca7d223398a2f935363bcb3c976',
     now() + interval '30 days', now()),
    ('6f37f685-0cce-4595-9d7e-760c99f474a3', '6f37f685-0cce-4595-9d7e-760c99f474b5',
     '6f37f685-0cce-4595-9d7e-760c99f474b5', 1,
     'd5e5e85355829108afd0c2ab9281b09f0c032cb98d72bb2fafeded51286fa861',
     now() - interval '1 day', now() - interval '2 days');

with fixture(ordinal, document_id, heading, body, concepts) as (values
    (0, '6f37f685-0cce-4595-9d7e-760c99f474b4'::uuid, 'Help desk location',
     'The help desk is beside the garden courtyard. || Help desk bagh ke sehan ke paas hai.',
     array['help', 'desk', 'location']),
    (1, '6f37f685-0cce-4595-9d7e-760c99f474b4'::uuid, 'Shuttle pickup',
     'The visitor shuttle picks up at the north gate. || Visitor shuttle north gate se milti hai.',
     array['shuttle', 'pickup']),
    (0, '6f37f685-0cce-4595-9d7e-760c99f474b5'::uuid, 'Cloakroom location',
     'The cloakroom is next to the south stairs. || Cloakroom janubi seedhiyon ke paas hai.',
     array['cloakroom', 'location'])
)
insert into medinexus.document_chunks
    (tenant_id, document_id, version_id, ordinal, page_number, heading, body, embedding)
select '6f37f685-0cce-4595-9d7e-760c99f474a3', f.document_id, f.document_id, f.ordinal,
       null, f.heading, f.body,
       array(select (select count(*)::real from unnest(f.concepts) as concept(value)
                     cross join lateral (select sha256(convert_to(concept.value, 'UTF8')) as hash) as digest
                     where (get_byte(digest.hash, 0) * 256 + get_byte(digest.hash, 1)) % 384 = bin)
             from generate_series(0, 383) as bin)::extensions.vector(384)
from fixture f;

create or replace function public.medinexus_pilot_search(pilot_tenant text, query_vector extensions.vector)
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
          when 'birch' then '6f37f685-0cce-4595-9d7e-760c99f474a3'::uuid
      end
      and h.slug = pilot_tenant || '-pilot'
      and v.published_at <= now() and v.expires_at > now()
      and c.embedding is not null
    order by c.embedding operator(extensions.<=>) query_vector, d.id, c.ordinal
    limit 8
$$;

commit;
