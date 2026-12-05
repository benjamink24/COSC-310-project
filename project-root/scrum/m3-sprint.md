Scrum Sprint Planning Meeting Notes
Sprint Goal: Complete the end-to-end food-delivery application (Customer -> Restaurant/Menu -> Cart -> Checkout -> Delivery -> Completion -> Reports)
Date: December 1st, 2026
Attendees: Benjamin Kelly, Manhar Khurana, Kai Maleniza, Maksym Pagette
Target Release Tag: m3-release

Sprint backlog & Task breakdown:

Deliveries
Owner: Kai & Maksym 50% (25% each)
- Implement delivery creation, driver assignment, retrieval, status progression, and completion endpoints/services
- Guard invalid trasnsitions, and duplicate active deliveries; keep order and delivery states in sync without partial writes
- Enforce authorization roles for order/delivery management operations
- add tests

Reporting & Order Lifecycle
Owner: Ben 25%
- Implement order retrieval, order history, state machine transitions, and cancelation rules
- Build read-only reports over persisted orders: revenue by restaurant (delivered orders only), most-ordered menu items, and order counts by status
- Handle empty datasets and document tie-breaking rules
- Enforce role checks for customer, restaurant-management, order/delivery-management, and reporting routes
- add tests

Docker 
Owner: Manhar 25%
- Write frontend and backend Dockerfile
- refactor duplicated logic, tighten coupling, and clean up dead code
- add/rewrite tests if needed

Team Workflow:
- Every task starts from a Github Issue with clear acceptance criteria linked on the project board.
- No self-approvals
- Every PR requires peer review before merging to main

Definition of Done:
- Code merged via reviewed PR with passing CI
- Cross-subsystem rules enforced on the backend
- OpenAPI schemas.status codes accurate
- Evidence logged for Decision Receipts (PR link + test/review reference)