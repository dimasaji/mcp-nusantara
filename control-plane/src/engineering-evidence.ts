export default {
  "blockers": [
    "CC05 consent/session ownership/retention remains open under approved temporary legacy preservation",
    "CC06 official oracle: two REVIEW_REQUIRED cases, one MISSING passport case; issuer/jurisdiction/validity/ingest authorization needed",
    "Approved filter grammar/authority metadata absent; nonempty filter safely rejected, not implemented",
    "Full native semantic-worker plus production RAG/store/model UI integration not verified",
    "Native Windows symlink privilege/security operational enforcement not reverified",
    "Production deployment, provisioned credentials/resources and launch-worker consistency unverified; no deployment authorized",
    "Current user runtime port8000 missing final model-control routes; explicit controlled restart/replacement authorization required",
    "Conversation recall memory-read semantics not defined/implemented; preserve legacy capture until CC05 decision"
  ],
  "preservation": {
    "status": "REVIEW_REQUIRED",
    "databaseInspectedNow": false,
    "explanation": "Bukti historis mencatat WAL/SHM tidak ditemukan pada pemeriksaan akhir. Penyebab dan pelaku tidak terbukti. Hash database utama saat itu tetap sama; ini tidak membuktikan keadaan logis database tetap sama.",
    "attribution": "NOT_VERIFIED",
    "reference": "docs/reports/weip-completion-20261009T104250Z/CHANGE_AUDIT.json",
    "id": "WEIP-COMP-DB-01"
  },
  "v1": "FAIL / HOLD",
  "gates": [
    {
      "status": "PASS",
      "detail": "Fixture registry and URL rejection tests; real official authority remains separately unverified.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Source registry/allowlist",
      "id": "WEIP-01"
    },
    {
      "status": "PASS",
      "detail": "Mock API acquisition/JSON/timeout tests; real official API NOT_RUN.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "API fetcher",
      "id": "WEIP-02"
    },
    {
      "status": "PASS",
      "detail": "Mock MIME, size, redirect, retry tests; no real source acquisition.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Web/PDF acquisition",
      "id": "WEIP-03"
    },
    {
      "status": "PASS",
      "detail": "Non-public/mixed/rebinding/redirect rejection and bounded-DNS regression; live TLS behavior NOT_RUN.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "SSRF/DNS",
      "id": "WEIP-04"
    },
    {
      "status": "REVIEW_REQUIRED",
      "detail": "API/web and PDF fail-closed controls tested. pypdf/PyPDF2/fitz unavailable; native extraction/resource isolation NOT_RUN.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Parsing/resources",
      "id": "WEIP-05"
    },
    {
      "status": "PASS",
      "detail": "Hash, metadata, binding and explicit owner-declared assurance tests; source authority not attested.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Provenance",
      "id": "WEIP-06"
    },
    {
      "status": "PASS",
      "detail": "Existing and new version/metadata/expiry tests passed.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Versions/expiry/conflict",
      "id": "WEIP-07"
    },
    {
      "status": "PASS",
      "detail": "Isolated directory and tamper/lifecycle tests; single writer only, not tamper-proof against a privileged malicious writer.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Staging/quarantine/audit",
      "id": "WEIP-08"
    },
    {
      "status": "REVIEW_REQUIRED",
      "detail": "Default deny, principal/binding/legacy rejection PASS offline; trusted production authorizer and approved official fixture absent.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Approval",
      "id": "WEIP-09"
    },
    {
      "status": "PASS",
      "detail": "Scoped offline PASS: approval/provenance rejection, temporary RAG ingestion, transaction failure injection and preservation of older documents. Latest targeted: 29 PASS; related regression: 208 PASS, 6 deselected. Active-store integration and runtime recovery NOT_VERIFIED.",
      "reference": "docs/reports/v1-remaining-20261009T182840/EXECUTION_RESULTS.json",
      "name": "V1 adapter",
      "id": "WEIP-10"
    },
    {
      "status": "NOT_AUTHORIZED",
      "detail": "No active integration. Preservation finding WEIP-COMP-DB-01 remains REVIEW_REQUIRED.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Active store",
      "id": "WEIP-11"
    },
    {
      "status": "DEFERRED",
      "detail": "Not executed or implemented.",
      "reference": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "name": "Crawling/deployment/V2",
      "id": "WEIP-12"
    }
  ],
  "v2": "DEFERRED",
  "capturedAt": "2026-10-09T13:07:04.106Z",
  "branch": "codex/fullroot-control-20261007",
  "head": "8f86bed38aca8e6b5a0bd365f3351ac9c0825eab",
  "weip": "PARTIAL / REVIEW_REQUIRED",
  "diskFingerprint": "sha256:0600d86dc183eb21052085c53ef5a26e3b273d27676c8f56e5af2c3bce06fc7b",
  "fingerprintScope": "SHA256 sorted app Python paths normalized to / + NUL + file SHA256 + newline; on-disk only, not loaded-process identity",
  "sources": [
    {
      "path": "docs/reports/v1-functional-closure-20261009-101736/REMAINING_GATES.json",
      "sha256": "d86cdd7af86cf1b6479e19d1af14758f1930f0a0576d7080a6e90177305d509c"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/BASELINE.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/CHANGE_AUDIT.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/IMPLEMENTATION_REPORT.md",
      "sha256": "6b2e4e30ee3be4f95c67f15bba7f666875bb63a3014e4d145cbe33b47c7722e8"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/regression-20261009-174852/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/regression-20261009-174852/results.xml",
      "sha256": "90b4ee20d4a89ec4aee222db5247d9add659d8e11971305cc7aff5e8ed6666ac"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/SCOPED_CHANGES.patch",
      "sha256": "f84b46a29ba14551d9518edc42264929370d3c13da3fbb40766ccc99d1937654"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174413/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174413/results.xml",
      "sha256": "edd1e475828dc2acaa27d2a4c4b95c5cb51967cf9f362286b7ef5eed4e84d6a3"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174735/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174735/results.xml",
      "sha256": "68035d75bc32ab173be6a3812cea5bcded110980a83eb278dac40755ffeb4606"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174841/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174841/results.xml",
      "sha256": "3b93970eb3c61600c89b5dd9e92468fd058fa083a3afacfd67a488a61851d25e"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/EXECUTION_RESULTS.json",
      "sha256": "4d224ffac35edd15c1f4653bb26135d059c57528607d0d1cc3999b020502943e"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/IMPLEMENTATION_REPORT.json",
      "sha256": "0fd02044978f6c48edbce4344c55a5fcdc4b2a6e5cd2e6511cb35088d6a36246"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/regression-20261009-183245/results.xml",
      "sha256": "ac0e9c6229d5c67dc1e6495131c8236480bb33a93766fe77d6cfc8c6daf41793"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/regression-20261009-183245/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/regression-20261009-183418/results.xml",
      "sha256": "17d369ae5731b62b2b67dae7fbaffd427aa744a0a1fcfe7ec5ac4afa8b358bab"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/regression-20261009-183418/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183120/results.xml",
      "sha256": "74121aaf9d0e74cef38f7c6f83165460e4d40c1c254de166758c39e6e73a2014"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183120/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183201/results.xml",
      "sha256": "d709a4b51cc3d9e0325965f8d6812b6fc9c13407632eb13250a14eb5a6164b0a"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183201/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183345/results.xml",
      "sha256": "ffcb8a811825951b444c9eea4b4e08a4ff41cfc3c01d610100f1aad63c62a927"
    },
    {
      "path": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183345/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185424/results.xml",
      "sha256": "fc9c763a7d9957f4b13af4d38a40776155e266c144905de082dae26eea01c314"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185424/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185632/results.xml",
      "sha256": "8c008d6fe5f61d439ff40452235c0525e98a3a26e436a40e6e09f4d50655c22f"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185632/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185646/results.xml",
      "sha256": "581213ac365b3a8eac0d0b2c493ff24084b96f12940b02d291c340a45db5b043"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185646/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185807/results.xml",
      "sha256": "4b19d019e91b0af4b29d72a990008436001278f326a451df6605a552e31c1a42"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185807/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185830/results.xml",
      "sha256": "58d7f44b7d10d7ba382cb1d9df27320c9e88ed8c3fe9fda49a27bc577f7cb178"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185830/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185852/results.xml",
      "sha256": "1538eaa402fd5b6a329ec8cc250e6a16ca58c688b81d7086cd5b7cd81de61e3a"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185852/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-190056/results.xml",
      "sha256": "82933323eef307aba2197f895d48aad94a57115d5429d00d875bb74d61a9a7bb"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-190056/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/stage1-20261009-184852/results.xml",
      "sha256": "05a7aa7b6d90923c59a3b7e09c049097982be4bf3f0cd934afc6e167f7fb2696"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/stage1-20261009-184852/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/stage1-final-20261009-184945/results.xml",
      "sha256": "7ae1fc2de98ec5094470e7e6364533491495facecdd1444ca43419bd027f6121"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/stage1-final-20261009-184945/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/stage1-fixed-20261009-184918/results.xml",
      "sha256": "fdbc15c21888366562683256fe9b1501e112b46eade2d22b53f121f4b465ad21"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/stage1-fixed-20261009-184918/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/workflow-20261009-185310/results.xml",
      "sha256": "3a8846d4263629a9521285097896b28c87689b866449702edda3e7b1f4d33120"
    },
    {
      "path": "docs/reports/openrouter-workflow-20261009T184538/workflow-20261009-185310/guards.json",
      "sha256": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356"
    },
    {
      "path": "docs/reports/human-console-recovery-20261009T200537/OWNER_DECISION.json",
      "sha256": "ddd09d0e3b00346fcba8fe8a1795a819f68a4a9231011f123614697725097bac"
    }
  ],
  "tests": [
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 6,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-174852",
      "tests": 154,
      "reference": "docs/reports/weip-completion-20261009T104250Z/regression-20261009-174852/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 53,
      "skipped": 0,
      "violations": [],
      "id": "targeted-20261009-174413",
      "tests": 9,
      "reference": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174413/results.xml",
      "failures": 9,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 53,
      "skipped": 0,
      "violations": [],
      "id": "targeted-20261009-174735",
      "tests": 9,
      "reference": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174735/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 53,
      "skipped": 0,
      "violations": [],
      "id": "targeted-20261009-174841",
      "tests": 16,
      "reference": "docs/reports/weip-completion-20261009T104250Z/targeted-20261009-174841/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 6,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-183245",
      "tests": 205,
      "reference": "docs/reports/v1-remaining-20261009T182840/regression-20261009-183245/results.xml",
      "failures": 1,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 6,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-183418",
      "tests": 208,
      "reference": "docs/reports/v1-remaining-20261009T182840/regression-20261009-183418/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 94,
      "skipped": 0,
      "violations": [],
      "id": "targeted-20261009-183120",
      "tests": 26,
      "reference": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183120/results.xml",
      "failures": 1,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 94,
      "skipped": 0,
      "violations": [],
      "id": "targeted-20261009-183201",
      "tests": 26,
      "reference": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183201/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 94,
      "skipped": 0,
      "violations": [],
      "id": "targeted-20261009-183345",
      "tests": 29,
      "reference": "docs/reports/v1-remaining-20261009T182840/targeted-20261009-183345/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-185424",
      "tests": 157,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185424/results.xml",
      "failures": 1,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 2,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-185632",
      "tests": 1,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185632/results.xml",
      "failures": 0,
      "errors": 1,
      "status": "ERROR"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-185646",
      "tests": 166,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185646/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-185807",
      "tests": 169,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185807/results.xml",
      "failures": 2,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-185830",
      "tests": 169,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185830/results.xml",
      "failures": 2,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-185852",
      "tests": 169,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-185852/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 3,
      "skipped": 0,
      "violations": [],
      "id": "regression-20261009-190056",
      "tests": 169,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/regression-20261009-190056/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 0,
      "skipped": 0,
      "violations": [],
      "id": "stage1-20261009-184852",
      "tests": 40,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/stage1-20261009-184852/results.xml",
      "failures": 1,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 0,
      "skipped": 0,
      "violations": [],
      "id": "stage1-final-20261009-184945",
      "tests": 40,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/stage1-final-20261009-184945/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    },
    {
      "exitCode": 1,
      "historical": true,
      "deselected": 0,
      "skipped": 0,
      "violations": [],
      "id": "stage1-fixed-20261009-184918",
      "tests": 40,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/stage1-fixed-20261009-184918/results.xml",
      "failures": 1,
      "errors": 0,
      "status": "FAIL"
    },
    {
      "exitCode": 0,
      "historical": true,
      "deselected": 0,
      "skipped": 0,
      "violations": [],
      "id": "workflow-20261009-185310",
      "tests": 57,
      "reference": "docs/reports/openrouter-workflow-20261009T184538/workflow-20261009-185310/results.xml",
      "failures": 0,
      "errors": 0,
      "status": "PASS"
    }
  ],
  "activeIntegration": "NOT_AUTHORIZED",
  "mode": "HISTORICAL_ARTIFACT_SNAPSHOT",
  "runtimeIdentity": "NOT_VERIFIED",
  "phases": [
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 0
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 1
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 2
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 3
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 4
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 5
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 6
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 7
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 8
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 9
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 10
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 11
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 12
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 13
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 14
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 15
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 16
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 17
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 18
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 19
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 20
    },
    {
      "status": "NOT_VERIFIED",
      "detail": "Bukti penerimaan yang terikat ke fase dan target build belum dipetakan. Status WEIP tidak mengesahkan fase ini.",
      "id": 21
    }
  ],
  "unavailableRuns": [
    {
      "name": "regression-20261009-185326",
      "status": "NOT_VERIFIED",
      "detail": "JUnit tidak lengkap setelah pemeriksaan subprocess platform diblokir. Exit 1; tidak dihitung sebagai PASS.",
      "reference": "docs/reports/openrouter-workflow-20261009T184538/IMPLEMENTATION_REPORT.json"
    }
  ],
  "verifiedCapabilities": [
    {
      "id": "WEIP-TEMP",
      "name": "WEIP ↔ RAG temporary store",
      "status": "IMPLEMENTED_VERIFIED_SCOPED",
      "detail": "Validasi dokumen, penolakan retrieval, transaksi dan rollback diuji pada store sementara. Integrasi aktif tetap NOT_AUTHORIZED.",
      "fingerprint": "",
      "fingerprintScope": "Source knowledge pada laporan diperiksa cocok; bukan identitas runtime.",
      "reference": "docs/reports/v1-remaining-20261009T182840/EXECUTION_RESULTS.json"
    },
    {
      "id": "OPENROUTER-LANGGRAPH",
      "name": "OpenRouter dan workflow LangGraph",
      "status": "IMPLEMENTED_VERIFIED_SCOPED_OFFLINE",
      "detail": "169 PASS, 0 FAIL, 0 SKIP, 3 deselected. Provider mock; Ollama tetap default. Workflow opsional nonaktif. Biaya aktual dan panggilan cloud nyata UNKNOWN.",
      "fingerprint": "sha256:11ced101d161a692fc7bcce289465e2d83b6462b6f9d282a79b3d056a4b1909f",
      "fingerprintScope": "Scoped source bytes, not full code closure or user-runtime identity.",
      "reference": "docs/reports/openrouter-workflow-20261009T184538/IMPLEMENTATION_REPORT.json"
    }
  ],
  "exclusionGroups": [
    {
      "name": "WEIP regression awal dan lanjutan",
      "detail": "6 deselected: actual_v2, dev_endpoint, consumers_correlation, empty_result, bootstrap_layers, owner_reads. Targeted selection memiliki jumlah tersendiri pada setiap run.",
      "reference": "docs/reports/v1-remaining-20261009T182840/EXECUTION_RESULTS.json"
    },
    {
      "name": "OpenRouter/LangGraph regression",
      "detail": "3 deselected: runtime_instances_differ_in_real_subprocesses, bootstrap_layers_preserve_provenance_and_secrets, owner_reads_dotenv_once_and_process_environment_wins. Membutuhkan subprocess atau bootstrap di luar scope offline.",
      "reference": "docs/reports/openrouter-workflow-20261009T184538/IMPLEMENTATION_REPORT.json"
    }
  ],
  "fixtureApproval": {
    "status": "OWNER_APPROVED_OFFLINE_FIXTURE_SCOPE",
    "verificationStatus": "NOT_RUN",
    "paths": [
      "C:/Users/dmaza/mcp-starter/data/knowledge/official_sources/ktp_el/tng-ktpel-001.md",
      "C:/Users/dmaza/mcp-starter/data/knowledge/official_sources/ktp_el/tng-ktpel-002.md",
      "C:/Users/dmaza/mcp-starter/data/knowledge/official_sources/ktp_el/tng-ktpel-003.md",
      "C:/Users/dmaza/mcp-starter/data/knowledge/official_sources/ktp_el/tng-ktpel-004.md"
    ],
    "reference": "docs/reports/human-console-recovery-20261009T200537/OWNER_DECISION.json",
    "sourceAuthentication": "NOT_VERIFIED",
    "operatorIdentity": "NOT_VERIFIED",
    "activeIntegration": "NOT_AUTHORIZED"
  }
};
