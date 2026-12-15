## Test Cost
- Tests follow the code: change or delete any test the change makes obsolete, no proof or approval needed; keep a lean set that proves features and UX. <!-- advice -->
- A PR runs only the tests its diff reaches; the full suite runs once per release. <!-- check: DL-125, DL-80 -->
- Load once, check many: no tests generated from a cross product of cheap dimensions. <!-- advice -->
- Wait on the page's ready signal, never on time. Detail: references/test-cost-guidance.md. <!-- advice -->
