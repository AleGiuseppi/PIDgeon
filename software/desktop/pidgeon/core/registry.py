"""Registro di sistemi, controllori e riferimenti (chiave -> classe)."""
PLANTS: dict[str, type] = {}
CONTROLLERS: dict[str, type] = {}
REFERENCES: dict[str, type] = {}


def _register(table, key):
    def deco(cls):
        cls.key = key
        table[key] = cls
        return cls
    return deco


def register_plant(key: str):
    return _register(PLANTS, key)


def register_controller(key: str):
    return _register(CONTROLLERS, key)


def register_reference(key: str):
    return _register(REFERENCES, key)
