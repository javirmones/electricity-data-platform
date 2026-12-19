select
    series,
    price_date,
    count(*) as price_points,
    round(avg(price_eur_mwh), 2) as avg_eur_mwh,
    min(price_eur_mwh) as min_eur_mwh,
    max(price_eur_mwh) as max_eur_mwh
from {{ ref('stg_prices') }}
group by series, price_date
