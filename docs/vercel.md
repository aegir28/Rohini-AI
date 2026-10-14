# Moving the frontend from Netlify to Vercel

`netlify.toml` stays as a backup. Everything it did now lives in `frontend/next.config.ts` (headers, CSP incl. the Supabase
storage host, landing-frame cache) and `frontend/vercel.json` (framework + build). Both hosts give the same result.
There were no redirects in `netlify.toml`, so nothing to port. Print/PDF is the browser print dialog on `/cases/<id>/print`
(no server part). Landing frames are plain files in `public/landing/` (11 MB) served with a 7-day cache.

**Licence note:** Vercel's free Hobby plan is for non-commercial use only. For a real product use Vercel Pro.

## Variables to copy from Netlify (Project Settings -> Environment Variables, Production)
| Name | Value |
| --- | --- |
| `NEXT_PUBLIC_API_MODE` | `http` |
| `NEXT_PUBLIC_API_BASE_URL` | the Render backend URL (https, no trailing slash) |
| `NEXT_PUBLIC_AUTH_MODE` | `supabase` |
| `NEXT_PUBLIC_SUPABASE_URL` | `https://<project>.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | the PUBLIC anon key (never the service-role key) |

Nothing else. Do not copy `CONTEXT` / `NETLIFY_*`; Vercel's own `VERCEL_ENV` is used (production = real services; previews use
sample data only, as before). These are build-time values: change one, then redeploy.

## Steps
1. vercel.com -> Add New -> Project -> import the GitHub repo, branch `develop` (or `main`).
2. **Root Directory: `frontend`**. Framework: Next.js (auto). Node 22.
3. Add the five variables above for **Production**, then Deploy.
4. Open the Vercel address; check the landing page, sign in, upload, report, Download (print) work.
5. Supabase -> Authentication -> URL Configuration: **Site URL** = `https://<your-vercel-address>`; add to **Redirect URLs**
   `https://<your-vercel-address>/**` (keep the Netlify one until you switch over).
6. Render -> backend service -> Environment: `ADVISORAI_CORS_ORIGINS` = comma-separated, no trailing slash, no `*`:
   `https://<netlify-address>,https://<your-vercel-address>` (add custom domain too). Save, wait for the redeploy.
7. If you use a custom domain, add it in Vercel (Settings -> Domains) and repeat steps 5-6 with that domain.
8. When happy, remove the Netlify address from Supabase and Render.
