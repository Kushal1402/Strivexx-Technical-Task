# Walkthrough notes

## Phase N — <name>
- Why: …
- Trade-off: …
- If asked "what would you change": …

## Likely questions (answer in your own words)
1. Why cookies instead of localStorage, and why aren't tokens in the JSON body?
2. Walk through refresh rotation and reuse detection. Why the 10-second grace window?
3. Why proxy the API through Next.js?
4. App Router vs Pages Router?
5. Two tabs refresh at the same time — what happens?
6. How does "log out all devices" take effect immediately?
7. How would you scale rate limiting?
8. How do the tests isolate the database?
9. What would you do with another week?

## Rehearsed live changes (do each once before the interview)
1. Access token TTL → 5 min (config + test assertion)
2. Add `phone` to the profile (model → Alembic revision → schema → zod → form → profile page)
3. Add a `manager` role that can view the user list (enum migration → require_role → nav)
4. Lower the login failure limit to 3 (config; show the test)
5. Add a new protected page (folder in (protected)/ + prefix in proxy.ts)
