select
    series,
    price_at,
    (price_at at time zone 'Europe/Madrid')::date as price_date,
    price_eur_mwh,
    price_eur_mwh / 1000 as price_eur_kwh,
    ingested_at
from {{ source('raw', 'prices') }}
