"""Active project roles; historical adapters and results remain reproducible."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class ModelProfile:
    role:str
    model:str
    route:str='codex'


ACTIVE_MODELS=MappingProxyType({
    'main':ModelProfile('main','gpt-6-luna'),
    'control':ModelProfile('control','gpt-6.2-sol'),
})
ARCHIVED_MODELS=('bonsai2-27b','gpt-6.2-astra')


def profile(role='main'):
    try:return ACTIVE_MODELS[role]
    except KeyError:raise ValueError('Choose active role main or control; no model fallback') from None


def default_scenario(role):
    profile(role)
    return 'panel' if role=='control' else 'transfer'
