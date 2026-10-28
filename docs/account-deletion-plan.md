# Account deletion: design, dry run and how to apply (nothing here has been applied)

## What the app and backend do
Settings → **Delete my account** → a confirmation screen (the person types `DELETE`) → `POST /api/v1/me/account-deletion`
with `{"confirm": "DELETE"}`. The backend then, in this order (each step can be repeated if one fails; the person sees a
calm "try again" and nothing is half-hidden):

1. Removes every stored file of the person (documents and photos) from private storage.
2. Calls `public.account_erase_prepare(owner)`: copies **paid credit orders only** into `public.account_erasure_orders`
   **without the owner id** (a fresh random id). Repeating it changes nothing.
3. Deletes the sign-in account through the Supabase Auth admin API. The database then removes, by the existing
   `on delete cascade` keys: profile, family members, cases, documents, analyses and reports, chat messages, question
   notes, usage rows, credit orders and the credit ledger.
4. Writes one audit entry: action `data.deletion`, scope `account`, **no actor**, target = one-way hash of the id, only the
   number of files as a count. No name, email or content.

## What is kept, and why
| Kept | Anonymised how | Why |
| --- | --- | --- |
| Paid credit orders (amount, quantity, currency, provider order and payment ids, dates) | owner id not copied | money record for accounting and refunds [LAWYER REVIEW: confirm this is allowed and for how long] |
| Earlier audit rows of the person | none possible: the table is append-only and has no foreign keys; they hold an actor **id** and codes, no content | audit integrity [LAWYER REVIEW] |
| Database backups | age out on Supabase's schedule | provider behaviour [TO CONFIRM: backup period] |

Removed, not kept: the credit ledger (credits are not money), every case and health record, files, chat.

## Files
- `supabase/migrations/20261102000001_account_deletion.sql` (additive) and `supabase/rollback/20261102000001_account_deletion.down.sql`.
- Backend: `app/services/account.py`, `app/auth/admin.py`, route `POST /me/account-deletion` in `app/api/me.py`,
  `SystemOperation.ACCOUNT_ERASE`. Tests: `backend/tests/unit/test_account_deletion.py`.

## Dry run (read-only SQL; run it in the Supabase SQL editor on the real project BEFORE applying)
Replace `<USER-ID>` with a **test** account's id. These only read.

```sql
-- 1. Which tables hold rows for the person (must all be covered by the cascade)?
select c.relname as table_name
from pg_constraint k
join pg_class c on c.oid = k.conrelid
where k.contype = 'f' and k.confrelid = 'auth.users'::regclass and k.confdeltype <> 'c';
-- Expected: no rows. A row here means a table that would BLOCK or ignore the delete.

-- 2. How many rows would go (profile, cases, documents, people, orders, ledger)?
select 'cases' t, count(*) from public.cases where owner_user_id = '<USER-ID>'
union all select 'documents', count(*) from public.documents where owner_user_id = '<USER-ID>'
union all select 'credit_orders', count(*) from public.credit_orders where owner_user_id = '<USER-ID>'
union all select 'credit_ledger', count(*) from public.credit_ledger where owner_user_id = '<USER-ID>';

-- 3. What would be kept (paid orders only)?
select provider, provider_order_id, quantity, amount_paise, currency, paid_at
from public.credit_orders where owner_user_id = '<USER-ID>' and status = 'paid';
```

## How to apply (by hand, when you decide)
1. Run the dry run above on a test account. 2. Apply the migration with the manual **Supabase Cloud deployment**
workflow (or `supabase db push`). 3. Make sure Render has `ADVISORAI_SUPABASE_URL` and the service-role key (already
needed for storage). 4. Delete a **test** account from the app and check: the sign-in is gone, files are gone, one
`data.deletion` audit row exists with no actor. Rollback: run the `.down.sql` file (it drops the anonymised order table).

## Not proven
The SQL function and the cascade were **not run against a database** (no database was touched). The unit tests cover the
order of steps, failures and the audit entry with fakes.
