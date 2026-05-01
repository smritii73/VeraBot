store = {
    "category": {},    # context_id -> payload
    "merchant": {},
    "customer": {},
    "trigger": {},
    "context_versions": {},   # (scope, context_id) -> version
    "fired_suppression_keys": set(),
    "conversations": {},      # conv_id -> [{role, body}]
    "conv_merchant": {},      # conv_id -> merchant_id
}