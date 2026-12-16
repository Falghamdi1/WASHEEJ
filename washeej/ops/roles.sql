-- Least privilege for the application. Run once by the database owner, after migrations.
-- :app_password is replaced by the caller (never written here).
CREATE ROLE washeej_app LOGIN PASSWORD :app_password;
GRANT USAGE ON SCHEMA public TO washeej_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO washeej_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO washeej_app;
-- history that must not be rewritten
REVOKE UPDATE, DELETE ON audit_log, case_events, evidence_items, investigations, alternative_explanations, recommendations, risk_assessments, model_versions, prediction_logs, decisions, approval_requests, approval_decisions FROM washeej_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO washeej_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO washeej_app
