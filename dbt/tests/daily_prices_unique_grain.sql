select series, price_date
from {{ ref('daily_prices') }}
group by series, price_date
having count(*) > 1
