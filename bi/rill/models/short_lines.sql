-- Refresh with bi/refresh.py. Only actual receipts through the cutoff reduce the balance.
select *, left(po, 8) as ticket,
    strftime(due, '%b %d') as promised,
    case when days > 0 then missing else 0 end as overdue_units
from read_csv('backlog.csv', header=true, types={'as_of':'DATE', 'due':'DATE', 'eta':'VARCHAR'})
