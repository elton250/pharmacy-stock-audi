# Staging / Test Environment

This environment is intentionally isolated from production.

## Services

- Render blueprint: `render.yaml`
- Render API: `pharmacy-stock-audit-staging-api`
- Render PostgreSQL: `pharmacy-stock-audit-staging-db`
- Netlify branch deploy: `staging` (expected URL: https://staging--pharmacy-stock-audit.netlify.app)

The staging Render service uses its own PostgreSQL database. Never copy the production DATABASE_URL or SECRET_KEY into staging.

## One-time setup

1. In Render, create a Blueprint Instance from this repository and select branch `staging`. Review the resources and free-plan limits before applying.
2. Wait for the staging database and API service to finish deploying. Confirm `/api/health` reports `{"status":"ok","database":"up"}`.
3. In Netlify, enable branch deploys for branch `staging`.
4. In the Netlify site's environment variables, set `VITE_API_BASE_URL` to the staging Render API origin (for example, `https://pharmacy-stock-audit-staging-api.onrender.com`) for the `staging` branch deploy context only. Do not set it for production.
5. Trigger a new deploy of branch `staging`, then confirm the browser's API calls go to the staging Render hostname.
6. Complete the one-time admin setup on the staging site. Use test-only credentials that are different from production.

## Safety rules

- Do not point staging at production data.
- Do not copy production users, sessions, medicines, transactions, or audit logs into staging.
- Only synthetic test data belongs here.
- Test cleanup must only run against the staging database and must preserve the admin account, roles, permissions, and cleanup audit trail.
- The free Render database is intended for temporary evaluation; check Render's current retention and resource limits before relying on it long-term.

## Current status

Infrastructure configuration is prepared in this branch. The Render Blueprint and Netlify branch deployment still require one-time activation in their dashboards; no production service or production database has been changed.
