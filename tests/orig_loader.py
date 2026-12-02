import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
def load_orig():
    """Lädt Tropfen 2.0 (braucht PyNaCl/argon2-API; hier über geprüfte Stubs auf Basis von „cryptography“)."""
    sys.path.insert(0, os.environ.get("TROPFEN_STUBS", os.path.join(HERE, "stubs_full")))
    from loadmod import load
    return load(os.environ.get("TROPFEN_ORIG", os.path.join(HERE, "ref", "Tropfen_2_0.py")), "ORIG")
