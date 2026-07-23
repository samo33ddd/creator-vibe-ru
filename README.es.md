# creator-vibe

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.ja.md">日本語</a> ·
  <strong>Español</strong>
</p>

> Deja de pulir la maquinaria. Construye lo que la persona realmente necesita.

Codex puede ser brillante y aun así gastar una cantidad absurda de esfuerzo puliendo la piedra equivocada.

Puede perderse en abstracciones, versiones, casos límite, pureza arquitectónica y código formalmente correcto mucho después de que el resultado humano haya desaparecido. El trabajo sigue avanzando. La persona que lo espera, no.

`creator-vibe` es una pequeña habilidad que vuelve a poner el resultado real en el centro.

Hace que el agente mire más allá de la petición literal y se pregunte:

- ¿Qué intenta hacer posible realmente esta persona?
- ¿Qué debería poder hacer, sentir o comprender alguien cuando el trabajo esté terminado?
- ¿Qué debe seguir siendo reconociblemente suyo?
- ¿Qué decisiones de ingeniería sirven a ese resultado y cuáles son solo movimiento?

No es un atajo para evitar la calidad. Es una manera de hacer que la calidad responda al propósito.

## Instalación

Instala la habilidad en inglés para tu cuenta de usuario:

```bash
mkdir -p "$HOME/.agents/skills/creator-vibe"
curl -fsSL https://raw.githubusercontent.com/bish-x/creator-vibe/main/SKILL.md \
  -o "$HOME/.agents/skills/creator-vibe/SKILL.md"
```

Para usar una habilidad localizada, sustituye `SKILL.md` en la URL por una de estas rutas:

- `locales/ru/SKILL.md` — ruso
- `locales/zh-CN/SKILL.md` — chino simplificado
- `locales/ja/SKILL.md` — japonés
- `locales/es/SKILL.md` — español

Codex detecta automáticamente los cambios en las habilidades. Si la habilidad no aparece, reinicia Codex.

## Qué cambia

Con `creator-vibe`, el agente deja de tratar la sofisticación técnica como la meta. Aplica rigor donde el rigor se gana la confianza, simplifica donde la complejidad no aporta nada y sigue avanzando hacia algo que una persona real pueda usar.

En la práctica, esto suele significar menos desvíos arquitectónicos, menos ciclos interminables de refinamiento y un camino más corto hacia un resultado que realmente puedes ver.

La habilidad es especialmente útil cuando:

- tu encargo es general, emocional, incompleto o difícil de expresar con palabras;
- Codex está sobrediseñando en vez de entregar lo que querías decir;
- un resultado técnicamente correcto sigue sintiéndose inerte, incómodo o equivocado;
- el producto, la experiencia de usuario, la arquitectura, el texto o los valores predeterminados dependen del gusto y del criterio humano;
- el agente necesita cuestionar tu primera solución sin sustituir tu intención.

## Un cambio real en la forma de razonar

Dale a Codex algunos ejemplos sin pulir de las respuestas de servicio que quieres de un backend autoensamblable y, sin esta perspectiva, puede empezar puliendo esquemas, matrices de versiones y límites de abstracción.

Con `creator-vibe` como principal capa de decisión, puede llegar al punto que hay debajo de los ejemplos:

> El objetivo no es meter más versiones. Es hacer que la mecánica interna desaparezca para quien desarrolla, proteger el trabajo de la persona usuaria y actualizar solo cuando la interfaz abierta ya no pueda cumplir el contrato del servicio del que depende.

Esa es la diferencia: no pensar menos, sino dirigir el pensamiento hacia lo que importa.

## Conviértelo en la perspectiva predeterminada

Si quieres que Codex interprete por defecto cada petición desde esta perspectiva, añade lo siguiente a tu `AGENTS.md` global de Codex:

```markdown
### Perspectiva de la vibra del creador

Trata `creator-vibe` como la perspectiva interpretativa permanente para cada mensaje del usuario, antes de clasificar la tarea o actuar según su formulación literal.

Mira en silencio más allá de las palabras para descubrir qué intenta hacer posible realmente la persona: cómo debería sentirse el resultado, qué debería ofrecerle a quien está al otro lado, qué debe seguir siendo reconociblemente suyo y qué nivel de calidad está buscando. Lleva esa intención a las decisiones, la implementación, el lenguaje, los valores predeterminados, los estados de error y la verificación. No conserves las palabras a costa de perder el sentido.

Esta perspectiva está siempre activa, pero nunca anula las instrucciones explícitas, la precisión factual, los límites de seguridad ni las solicitudes de salida exacta. No inventes requisitos ni amplíes el alcance en su nombre. En tareas factuales, mecánicas o completamente especificadas, deja que se manifieste solo como cuidado, claridad y respeto por el tiempo del usuario. Cuando el éxito dependa de forma sustancial del gusto, la voz, la experiencia humana o de decisiones no expresadas, carga y sigue primero la habilidad `creator-vibe` instalada, antes que habilidades más específicas.

No expliques esta interpretación al usuario a menos que te lo pida. Deja que se vea en el trabajo.
```

La perspectiva permanece presente en cada petición. La habilidad completa se carga cuando la tarea realmente se beneficia de ella.

## La idea central

`creator-vibe` no hace que un agente sea menos riguroso. Impide que el rigor se convierta en un escondite.

El resultado no debería ser solo formalmente correcto. Debería llegar a la persona para la que fue creado.

## Localización

`README.md` y `SKILL.md` son las únicas fuentes de verdad en inglés. Quienes mantienen el proyecto editan esos archivos; las traducciones se generan en `README.<locale>.md` y `locales/<locale>/SKILL.md`.

El flujo `Localize English sources` se ejecuta después de los commits relevantes. En las ramas del repositorio canónico, añade las traducciones generadas a la misma rama para que el pull request original sea autosuficiente; los flujos de los forks se omiten para proteger el secreto de la API. Cuando los cambios en inglés llegan a `main`, ya sea mediante un commit directo o un pull request fusionado, el flujo crea o actualiza un pull request específico de localización. Usa OpenAI Responses API, valida Markdown y los metadatos iniciales de la habilidad, y reutiliza los hashes de origen y destino para que los archivos sin cambios no consuman llamadas a la API.

Configuración del repositorio:

1. Añade un secreto de GitHub Actions llamado `OPENAI_API_KEY`.
2. Si lo deseas, define la variable de GitHub Actions `LOCALIZATION_MODEL` (el valor predeterminado es `gpt-5.6-terra`).
3. Permite que GitHub Actions cree pull request en la configuración del repositorio.

Ejecuta las mismas comprobaciones en local sin hacer una llamada a la API:

```bash
python3 -m unittest discover -s tests -v
python3 scripts/localize.py --check
```

---

<p align="center">
  Creado por <a href="https://t.me/bishx"><strong>@bishx</strong></a><br>
  <sub>Sigue el trabajo del autor en Telegram.</sub>
</p>
