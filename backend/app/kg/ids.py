"""Mapping between external ids (client-1, tech-1) and graph node ids (CL-1, TECH-1)."""
from __future__ import annotations


def client_node(client_id: str) -> str:
    return "CL-" + client_id.split("-")[-1]


def tech_node(tech_id: str) -> str:
    return "TECH-" + tech_id.split("-")[-1]


def machine_type_node(canonical: str) -> str:
    return "MT-" + canonical
