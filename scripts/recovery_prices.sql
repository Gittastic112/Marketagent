\set ON_ERROR_STOP on
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL DateStyle = 'ISO, YMD';
SET LOCAL extra_float_digits = 3;
SELECT jsonb_build_object('id',p.id,'sha256',encode(sha256(convert_to(to_jsonb(p)::text,'UTF8')),'hex'),
 'eligible', p.company_id IS NOT NULL AND p.price>0 AND p.as_of_date<=current_date
 AND p.source_timestamp<=p.observed_at AND p.observed_at<=now()
 AND p.claim_type='Fact' AND p.provider_name<>'' AND (p.source_url IS NOT NULL OR p.import_run_id IS NOT NULL))::text
FROM public.market_prices p ORDER BY p.id;
COMMIT;
