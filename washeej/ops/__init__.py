"""WASHEEJ platform layer: who may see what, and what people do about a case. SYNTHETIC DEMO PRODUCT.

Sits above the engine and never changes a verdict: it reads engine cases and records assignments, escalations, actions,
notifications and an audit trail in a database. Off unless DATABASE_URL is set (docs/platform/02_Design.md).
Not banking-grade security and not production software.
"""
