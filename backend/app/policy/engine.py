"""Compatibility imports for the original gate policy interface."""
from app.policy.policy_engine import GatePolicyDecision as PolicyDecision
from app.policy.policy_engine import PolicyEngine

__all__ = ["PolicyDecision", "PolicyEngine"]
