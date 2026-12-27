begin;

do $$
begin
    update medinexus.document_chunks
    set body = body || ' || Help desk maghribi darwaze ke paas hai.'
    where tenant_id = '6f37f685-0cce-4595-9d7e-760c99f474a1'
      and document_id = '6f37f685-0cce-4595-9d7e-760c99f474b1'
      and version_id = document_id and ordinal = 0 and page_number = 2
      and body = 'The help desk is by the west entrance.';
    if not found then raise exception 'Unexpected Cedar help fixture'; end if;

    update medinexus.document_chunks
    set body = body || ' || Help desk east lobby ke samne hai.'
    where tenant_id = '6f37f685-0cce-4595-9d7e-760c99f474a2'
      and document_id = '6f37f685-0cce-4595-9d7e-760c99f474b2'
      and version_id = document_id and ordinal = 0 and page_number is null
      and body = 'The help desk is opposite the east lobby.';
    if not found then raise exception 'Unexpected Maple help fixture'; end if;
end $$;

insert into medinexus.documents (tenant_id, id, title) values
    ('6f37f685-0cce-4595-9d7e-760c99f474a1', '6f37f685-0cce-4595-9d7e-760c99f474b3', 'Cedar Demo Visitor FAQ');

insert into medinexus.document_versions
    (tenant_id, document_id, id, version_number, sha256, expires_at, published_at)
values ('6f37f685-0cce-4595-9d7e-760c99f474a1', '6f37f685-0cce-4595-9d7e-760c99f474b3',
        '6f37f685-0cce-4595-9d7e-760c99f474b3', 1,
        '7a30f2de19a31bf94ca9c76dd9688472bd8b9d5739f2cce1d0b0e31af0ef8037',
        now() + interval '30 days', now());

insert into medinexus.document_chunks
    (tenant_id, document_id, version_id, ordinal, page_number, heading, body, embedding)
select '6f37f685-0cce-4595-9d7e-760c99f474a1', '6f37f685-0cce-4595-9d7e-760c99f474b3',
       '6f37f685-0cce-4595-9d7e-760c99f474b3', 0, null, 'Visitor badges',
       'Collect visitor badges from the security desk. || Visitor badge security desk se lein.',
       array(select (select count(*)::real from unnest(array['visitor','badge']) as concept(value)
                     cross join lateral (select sha256(convert_to(concept.value, 'UTF8')) as hash) as digest
                     where (get_byte(digest.hash, 0) * 256 + get_byte(digest.hash, 1)) % 384 = bin)
             from generate_series(0, 383) as bin)::extensions.vector(384);

commit;
