# Exam Radar 2027

A static dashboard tracking ten Indian undergraduate entrance exams.

## Daily monitor
GitHub Actions runs at 04:00 UTC (09:30 India Standard Time) and records whether the official portals respond. Scheduled workflows can be delayed by GitHub and are not guaranteed to start at the exact minute.

The monitor deliberately checks **reachability only**. It does not scrape or certify application dates, exam dates, cutoffs or ranks. Verify all admissions decisions on the official links shown in the dashboard.

## Deployment
Static site; serve `index.html` from the repository root. Vercel can deploy it as a static project.
