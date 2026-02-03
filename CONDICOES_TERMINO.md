# Como Funcionam as Condições de Término

## O que são?

As condições de término (`with_termination_condition`) são funções que o Agent Framework chama **após cada mensagem** para decidir se o workflow deve parar ou continuar.

## Como Funcionam

```python
def termination_condition(messages):
    """
    Esta função é chamada APÓS CADA MENSAGEM no workflow.
    
    Parâmetro:
        messages: Lista de TODAS as mensagens da conversa até agora
    
    Retorno:
        True = Para o workflow (termina)
        False = Continua o workflow (próximo agente fala)
    """
    # Exemplo simples: para após 5 mensagens
    if len(messages) >= 5:
        return True  # Termina
    
    return False  # Continua
```

## Quando é Chamada?

1. **Após cada mensagem** (user ou assistant)
2. **Antes de decidir** qual agente falar em seguida
3. **Recebe todas as mensagens** da conversa até o momento

## Exemplos Práticos

### Exemplo 1: Limite de Mensagens
```python
def termination_condition(messages):
    # Para após 10 mensagens de assistant
    total = sum(1 for msg in messages if msg.role == Role.ASSISTANT)
    return total >= 10
```

### Exemplo 2: Palavras de Encerramento
```python
def termination_condition(messages):
    # Para se encontrar palavras de encerramento
    for msg in messages:
        text = getattr(msg, "text", "").lower()
        if "encerrar" in text or "tchau" in text:
            return True
    return False
```

### Exemplo 3: Detecção de Loop
```python
def termination_condition(messages):
    # Para se o mesmo agente falar 3 vezes seguidas
    if len(messages) < 3:
        return False
    
    last_3 = messages[-3:]
    authors = [getattr(msg, "author_name", None) for msg in last_3]
    
    # Se os últimos 3 são do mesmo agente (e não é Supervisor)
    if len(set(authors)) == 1 and authors[0] != "Supervisor":
        return True
    
    return False
```

## Sem Condição de Término

Quando você **não** define uma condição de término:
- O workflow depende **100% dos prompts** para decidir quando parar
- O Supervisor precisa indicar `NEXT_SPEAKER: TERMINATE` no prompt
- Pode continuar indefinidamente se o prompt não indicar término

## Vantagens e Desvantagens

### Com Condição de Término:
✅ **Vantagens:**
- Controle programático garantido
- Evita loops infinitos
- Limites de segurança

❌ **Desvantagens:**
- Pode terminar prematuramente
- Pode interferir com a lógica dos prompts
- Mais complexo

### Sem Condição de Término:
✅ **Vantagens:**
- Controle total pelos prompts
- Mais flexível
- Mais simples

❌ **Desvantagens:**
- Risco de loops infinitos
- Depende totalmente dos prompts
- Pode não terminar se o prompt não indicar

## Como Usar no Seu Código

```python
workflow = (
    GroupChatBuilder()
    .with_agent_orchestrator(supervisor)
    .participants(list(agents.values()))
    .with_termination_condition(termination_condition)  # Opcional
    .build()
)
```

Se você **não** usar `.with_termination_condition()`, o workflow só termina quando:
- O Supervisor indicar `NEXT_SPEAKER: TERMINATE` no prompt
- Ou ocorrer algum erro
