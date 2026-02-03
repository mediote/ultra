"""
Tool para obter informações climáticas
"""


def obter_clima(cidade: str = "São Paulo", estado: str = "SP") -> str:
    """
    Obtém informações climáticas atuais e previsão do tempo para uma cidade.

    Args:
        cidade: Nome da cidade (padrão: São Paulo)
        estado: Sigla do estado (padrão: SP)

    Returns:
        String com informações climáticas formatadas
    """
    # Dados mockados - em produção, isso viria de uma API meteorológica real
    dados_clima = {
        "São Paulo": {
            "temperatura_atual": 25,
            "sensacao_termica": 27,
            "umidade": 65,
            "condicao": "Parcialmente nublado",
            "vento": "15 km/h",
            "previsao_hoje": "Máxima de 28°C, mínima de 20°C. Possibilidade de chuva isolada à tarde.",
            "previsao_amanha": "Máxima de 26°C, mínima de 19°C. Céu parcialmente nublado.",
            "alerta": None,
        },
        "Rio de Janeiro": {
            "temperatura_atual": 32,
            "sensacao_termica": 35,
            "umidade": 75,
            "condicao": "Ensolarado",
            "vento": "12 km/h",
            "previsao_hoje": "Máxima de 34°C, mínima de 24°C. Sol com algumas nuvens.",
            "previsao_amanha": "Máxima de 33°C, mínima de 23°C. Possibilidade de chuva à tarde.",
            "alerta": None,
        },
        "Belo Horizonte": {
            "temperatura_atual": 22,
            "sensacao_termica": 24,
            "umidade": 55,
            "condicao": "Nublado",
            "vento": "18 km/h",
            "previsao_hoje": "Máxima de 24°C, mínima de 18°C. Chuva moderada prevista.",
            "previsao_amanha": "Máxima de 23°C, mínima de 17°C. Céu nublado com possibilidade de chuva.",
            "alerta": "Atenção: Previsão de chuva moderada a forte entre 14h e 18h.",
        },
    }

    # Busca dados da cidade ou usa São Paulo como padrão
    clima = dados_clima.get(cidade, dados_clima["São Paulo"])

    resultado = f"""🌤️ **Condições Climáticas - {cidade}/{estado}**

**Temperatura Atual:** {clima['temperatura_atual']}°C (sensação térmica: {clima['sensacao_termica']}°C)
**Condição:** {clima['condicao']}
**Umidade:** {clima['umidade']}%
**Vento:** {clima['vento']}

**Previsão para Hoje:**
{clima['previsao_hoje']}

**Previsão para Amanhã:**
{clima['previsao_amanha']}
"""

    if clima["alerta"]:
        resultado += f"\n⚠️ **ALERTA:** {clima['alerta']}"

    return resultado
