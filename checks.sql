-- CHECK 1. Claim fields against the usage report (joined on ISRC)
select c.licensor, c.claim_id, c.title,
       c.resource_id as claimed_id, d.resource_id as dsr_id,
       c.usages as claimed_usages, d.usages as dsr_usages,
       c.resource_id <> d.resource_id as bad_resource_id,
       c.usages <> d.usages as bad_usages,
       c.sales_tx <> d.sales_tx as bad_sales_tx,
       c.work_id = '' as missing_work_id
from claims c left join dsr_usage d on d.isrc = c.isrc
order by c.licensor, c.claim_id;

-- CHECK 2. Amount recalculated from the claim's own revenue, share and tariff
select licensor, claim_id, title, amount,
       round(rev_eur * share / 100 * tariff_pct / 100, 2) as recalculated,
       round(amount - rev_eur * share / 100 * tariff_pct / 100, 2) as difference
from claims order by licensor, claim_id;

-- CHECK 3. Claimed revenue against the DSR pro-rata revenue (GBP, on claimed usages)
select c.licensor, c.claim_id, c.title, round(c.rev_gbp, 2) as claimed_rev,
       round(c.usages * s.net_revenue / s.total_usages, 2) as dsr_rev_on_claimed_usages
from claims c cross join dsr_summary s order by c.licensor, c.claim_id;

-- CHECK 4. Combined share per recording, before and after correction
select c.isrc, min(c.title) as title, sum(c.share) as share_before,
       sum(case when c.licensor = 'Licensor1' then coalesce(k.share_new, c.share) else c.share end) as share_after
from claims c left join corrections k on c.licensor = 'Licensor1' and k.claim_id = c.claim_id
group by c.isrc order by share_before desc;

-- CHECK 5. Header totals and exchange rates
select h.licensor, h.controller_name, h.total, round(sum(c.amount), 2) as sum_of_lines,
       h.fx, p.expected_fx
from claim_header h join claims c using (licensor) cross join params p group by h.licensor;

-- CHECK 6. Correction file against the usage report
select k.claim_id, k.title, k.usages, d.usages as dsr_usages, k.sales_tx, d.sales_tx as dsr_sales_tx,
       k.amount_old, k.amount_new, k.delta,
       round(k.rev_eur * k.share_new / 100 * 0.10, 2) as recalculated, k.fx
from corrections k join dsr_usage d on d.resource_id = k.resource_id order by k.claim_id;

-- CHECK 7. Final position against an independent recalculation (EUR)
with final as (
  select c.licensor, c.claim_id, c.isrc, c.title, c.amount as original,
         case when c.licensor = 'Licensor1' then coalesce(k.amount_new, c.amount) else c.amount end as final_amount,
         case when c.licensor = 'Licensor1' then coalesce(k.share_new, c.share) else c.share end as share
  from claims c left join corrections k on c.licensor = 'Licensor1' and k.claim_id = c.claim_id)
select f.licensor, f.claim_id, f.title, f.original, f.final_amount, f.share,
       round(d.usages * s.net_revenue / s.total_usages * p.expected_fx * f.share / 100 * 0.10, 2) as recalculated,
       round(f.final_amount - d.usages * s.net_revenue / s.total_usages * p.expected_fx * f.share / 100 * 0.10, 2) as difference
from final f join dsr_usage d using (isrc) cross join dsr_summary s cross join params p
union all
select f.licensor || ' total', null, null, round(sum(f.original),2), round(sum(f.final_amount),2), null,
       round(sum(d.usages * s.net_revenue / s.total_usages * p.expected_fx * f.share / 100 * 0.10), 2),
       round(sum(f.final_amount - d.usages * s.net_revenue / s.total_usages * p.expected_fx * f.share / 100 * 0.10), 2)
from final f join dsr_usage d using (isrc) cross join dsr_summary s cross join params p group by f.licensor
order by 1, 2;
