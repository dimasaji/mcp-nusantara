# DAFDUK-24 public pilot

The public path is opt-in. Leave NUS_DAFDUK24_PUBLICATION_FILE unset until the owner has approved public paraphrases for procedure and duration. Keep the JSON outside the repository, under the deployment administrator's write access. Use one file for the two approved answers and replace it atomically when the approved revision changes.

The JSON schema lives in app/knowledge/public_dafduk24.py. Its inputs are the actual reviewed document_id, current version_id, PDF SHA-256, public revision label, and procedure/duration objects. Each answer object has approved public text, a physical page (one-based) and an extraction block ID on that page. The document must be Aktif with confirmed_current metadata for DAFDUK-24 and a COMPLETE extraction. Recheck the labels and paraphrases against the official version before enabling them. Fixture values supplied by tests are for development.

Expect the public response to give procedure and conditional duration through /v1/chat in one session. The response citation contains only the public SOP identifier, title, revision and page. A revoked approval, changed version/hash or missing block makes the approval invalid. Replay and public history recheck the current approval.

Development verification used FastAPI TestClient and test fixture responses for the review/extraction components. Run tests/test_chat_contract.py and tests/test_v1_knowledge_reuse_rebind.py. For official acceptance record the actual approved PDF, test browser on PC Windows and Instabox 2, and repeat after restart on the same commit and source hash. This branch covers the procedure and duration scenario for DAFDUK-24.
