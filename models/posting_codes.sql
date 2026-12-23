-- Exact codes reviewed against descriptions in the UCI deliveries.
select *
from (values
    ('DCGS0076', 'merchandise'),
    ('POST', 'postage'),
    ('DOT', 'postage'),
    ('C2', 'postage'),
    ('BANK CHARGES', 'fee'),
    ('AMAZONFEE', 'fee'),
    ('CRUK', 'fee'),
    ('D', 'discount'),
    ('M', 'manual'),
    ('S', 'sample'),
    ('B', 'administrative_adjustment'),
    ('ADJUST', 'administrative_adjustment'),
    ('ADJUST2', 'administrative_adjustment')
) as codes(stock_code, code_category)
