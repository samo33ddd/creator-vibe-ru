# creator-vibe

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.ru.md">Русский</a> ·
  <strong>简体中文</strong> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.es.md">Español</a>
</p>

> 别再打磨机器了。去做那个人真正需要的东西。

Codex 可以聪明绝顶，却依然把荒谬多的精力花在打磨错误的石头上。

它会钻进抽象、版本、边界情况、架构纯粹性和形式上正确的代码里久久不出，哪怕人的真正需求早已从工作中消失。工作看似一直在推进，等待结果的人却寸步未前。

`creator-vibe` 是一个小巧的技能，它把真正的结果重新放回中心。

它让代理越过提示词的字面意思，追问：

- 这个人真正想让什么成为可能？
- 工作完成后，别人应该能够做什么、感受到什么，或理解什么？
- 什么必须保留鲜明而可辨的作者印记？
- 哪些工程决策服务于这个结果，哪些只是在制造忙碌？

这不是绕开质量的捷径，而是让质量为目的负责的方法。

## 安装

为你的用户账户安装英文版技能：

```bash
mkdir -p "$HOME/.agents/skills/creator-vibe"
curl -fsSL https://raw.githubusercontent.com/bish-x/creator-vibe/main/SKILL.md \
  -o "$HOME/.agents/skills/creator-vibe/SKILL.md"
```

如需本地化技能，请将 URL 中的 `SKILL.md` 替换为以下路径之一：

- `locales/ru/SKILL.md` — 俄语
- `locales/zh-CN/SKILL.md` — 简体中文
- `locales/ja/SKILL.md` — 日语
- `locales/es/SKILL.md` — 西班牙语

Codex 会自动检测技能变更。如果技能没有出现，请重启 Codex。

## 它改变了什么

有了 `creator-vibe`，代理不再把技术复杂度当作终点。它在严谨能够赢得信任的地方保持严谨，在复杂度毫无价值的地方化繁为简，并始终朝着真实的人能够使用的成果前进。

在实践中，这往往意味着更少的架构迷航、更少无休止的润色循环，以及更短的路径，让你真正看见结果。

这个技能尤其适合以下情况：

- 你的简述很高层、充满情绪、不完整，或难以用语言说清；
- Codex 忙于过度设计，却没有交付你真正想要的东西；
- 结果在技术上正确，却依然显得无生命、别扭或不对劲；
- 产品、用户体验、架构、文案或默认设置依赖品味与人的判断；
- 代理需要质疑你的第一个方案，但不能替换你的意图。

## 推理方式的真正转变

如果你给 Codex 几个原始的服务响应示例，希望自组装后端生成类似结果，没有这层视角时，它可能先去打磨模式、版本矩阵和抽象边界。

当 `creator-vibe` 成为首要决策层，它就能触及样例之下真正的目标：

> 目标不是塞进更多版本，而是让开发者不必感知内部机制，保护用户的工作，并且只在开放接口已无法满足所依赖服务的契约时才更新。

区别就在这里：不是少思考，而是把思考对准真正重要的事。

## 将它设为默认视角

如果你希望 Codex 默认通过这层视角理解每一条提示，请把下面内容加入你的全局 Codex `AGENTS.md`：

```markdown
### 创作者感觉视角

在对任务分类或按字面采取行动之前，把 `creator-vibe` 作为理解每条用户消息的持久视角。

默默越过文字本身，判断用户真正想让什么成为可能：结果应该带来怎样的感受，应该给予另一端的人什么，哪些部分必须保留鲜明的作者印记，以及用户追求怎样的质量标准。让这个意图贯穿决策、实现、语言、默认设置、失败状态与验证。不要保住了字面，却丢掉了真正的目的。

这层视角始终有效，但绝不能凌驾于明确指令、事实准确性、安全边界或精确输出要求之上。不要借它虚构需求或扩大范围。对于事实性、机械性或规格完整的任务，它只应体现为用心、清晰和对用户时间的尊重。当成功实质上取决于品味、声音、人的体验或未明说的选择时，先加载并遵循已安装的 `creator-vibe` 技能，再使用更具体的技能。

除非用户询问，否则不要向用户解释这种理解。让它体现在工作本身。
```

这层视角会存在于每条提示中。只有任务确实能从中受益时，才加载完整技能。

## 真正的意义

`creator-vibe` 不会让代理变得不严谨。它只是不让严谨成为藏身之处。

结果不应仅仅在形式上正确。它应该真正抵达那个为之而做的人。

## 本地化

`README.md` 和 `SKILL.md` 是仅有的英文事实来源。维护者只编辑这两个文件；翻译会生成到 `README.<locale>.md` 和 `locales/<locale>/SKILL.md`。

`Localize English sources` 工作流会在相关提交后运行。在主仓库的分支上，它会把生成的翻译提交回同一分支，让原 pull request 保持完整；为了保护 API 密钥，分叉仓库中的工作流会被跳过。当英文变更通过直接提交或合并 pull request 进入 `main` 时，工作流会创建或更新一个专用的本地化 pull request。它使用 OpenAI Responses API，验证 Markdown 与技能前置元数据，并复用源文件和目标文件的哈希，因此未变化的文件不会消耗 API 调用。

仓库设置：

1. 添加名为 `OPENAI_API_KEY` 的 GitHub Actions 密钥。
2. 可选设置 GitHub Actions 变量 `LOCALIZATION_MODEL`（默认值为 `gpt-5.6-terra`）。
3. 在仓库设置中允许 GitHub Actions 创建 pull request。

无需调用 API，即可在本地运行相同检查：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/localize.py --check
```

---

<p align="center">
  由 <a href="https://t.me/bishx"><strong>@bishx</strong></a> 创作<br>
  <sub>在 Telegram 关注作者的工作。</sub>
</p>
