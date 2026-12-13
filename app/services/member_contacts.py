"""Bounded contact validation; errors never contain the submitted address."""

import re


def normalize_email(value):
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("E-Mail-Adresse muss Text sein")
    value = value.strip()
    if not value:
        return None
    if len(value) > 254 or not value.isascii() or value.count("@") != 1:
        raise ValueError("E-Mail-Adresse ist ungültig (maximal 254 Zeichen)")
    local, domain = value.split("@")
    labels = domain.split(".")
    if (
        not 1 <= len(local) <= 64
        or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~.-]+", local)
        or local.startswith(".")
        or local.endswith(".")
        or ".." in local
        or len(labels) < 2
        or any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label) for label in labels)
        or not re.fullmatch(r"[A-Za-z]{2,63}", labels[-1])
    ):
        raise ValueError("E-Mail-Adresse ist ungültig")
    return local + "@" + domain.lower()
