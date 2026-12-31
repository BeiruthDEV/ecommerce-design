from app.export_openapi import CONTRACT, render


def test_contrato_versionado_esta_atualizado():
    """Toda mudança de contrato aparece no diff de docs/openapi.json."""
    assert CONTRACT.read_text(encoding="utf-8") == render(), (
        "O contrato mudou: rode `python -m app.export_openapi` e registre o efeito "
        "para clientes em docs/api-changes.md"
    )
