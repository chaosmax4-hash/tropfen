from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
class Type: ID = 2
def hash_secret_raw(secret, salt, time_cost, memory_cost, parallelism, hash_len, type, version=19):
    assert type == Type.ID
    return Argon2id(salt=salt, length=hash_len, iterations=time_cost, lanes=parallelism, memory_cost=memory_cost).derive(secret)
