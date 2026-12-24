from pydantic import BaseModel, Field, SecretStr


class AiModelPreferenceUpdate(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=128)
    api_key: str | None = Field(default=None, max_length=512)


class ProviderModelsRequest(BaseModel):
    api_key: SecretStr = Field(min_length=1, max_length=512)


class AiModelDescriptor(BaseModel):
    id: str
    label: str
    is_default: bool = False


class AiProviderDescriptor(BaseModel):
    id: str
    label: str
    available: bool
    env_configured: bool = False
    is_default: bool = False
    has_user_key: bool = False
    default_model: str | None = None
    models: list[AiModelDescriptor]


class AiModelPreferenceResponse(BaseModel):
    provider: str
    model: str
    has_api_key: bool = False


class AiModelsResponse(BaseModel):
    providers: list[AiProviderDescriptor]
    preference: AiModelPreferenceResponse | None = None
    default_provider: str = "openrouter"
    default_model: str = "openrouter/free"
