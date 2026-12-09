## Test Cost
- A PR runs only the tests its diff reaches; the full suite runs once per release. <!-- check: DL-125, DL-80 -->
- Load once, check many: no tests generated from a cross product of cheap dimensions. <!-- advice -->
- Wait on the page's ready signal, never on time. Detail: references/test-cost-guidance.md. <!-- advice -->
