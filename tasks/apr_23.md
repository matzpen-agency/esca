# tasks

- make sure the pointers and data purge runs on cron scedule / gets cleaned automatically after the retention period of the project. so, go over each project and purge any data that is older than the projects retention period.
- in the project creation form, we should validate that the retention policy is valid. the smallest retention period is 1 hour, and the largest is 7 days. those hard limits should be configured in env vars.
- add an option to edit the retension policy of a specific project in the UI, and make the necessary changes in the backend
- add an admin page that can show current system metrics (like number of api keys, projects, etc), and manage project quotas. I want to see storage usage by project, sorted by largest user.
- the system health page should be part of the admin page, and include real health checks
- please remove the settings page.
- in the add new api key dialog, the project select is too small compared to the rest of the fields. please make sure it looks good
- update the readme