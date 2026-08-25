---
name: unit-test
description: 单元测试技能。当需要写单元测试、运行测试、修复失败的测试时使用（任何项目可用）
---

# unit-test：单元测试

## 第一步：弄清这个项目的测试环境

1. 看 package.json 的 scripts 里有没有 test 相关命令
2. 看装了什么测试工具（package.json 的 devDependencies / dependencies）：
   - `vitest` → 用 Vitest
   - `jest` → 用 Jest
   - 都没有 → 告诉用户「这个项目还没装测试工具」，询问是否安装 Vitest（现代项目首选，和 Vite 同家族、配置最少）
3. 有测试配置文件（vitest.config.ts、jest.config.js 等）就按配置跑，不要自己发明新配置

## 第二步：写测试的规范

- **测试文件放哪**：与源码同目录，文件名加 `.test`，如 `src/shared/textUtils.ts` 的测试是 `src/shared/textUtils.test.ts`
- **只测纯逻辑**：计算、格式转换、去重判断这类「输入什么就输出什么」的函数；不测需要界面点击或真实数据库文件的部分
- **纯逻辑藏得深怎么办**：如果函数所在文件引用了 Electron、数据库等重依赖（测试跑不起来），先把纯函数抽到独立的纯逻辑文件再测——这也是顺便把代码整理得更清爽
- **写法**：
  - 用 `describe` 分组（组名：函数名 + 做什么），每个 `it` 用中文写清「什么情况下应该得到什么结果」
  - 正常情况和异常情况都要测（比如日期函数要测「合法日期能通过」也要测「月份 13 返回 null」）
  - Vitest 写法：`import { describe, expect, it } from 'vitest'`

## 第三步：跑测试并如实汇报

- 跑测试：`npm test`（大多数项目）或 `npx vitest run` / `npx jest`
- 全部通过 → 告诉用户「✅ N 个测试全部通过」
- 有失败 → 把失败的测试名、预期结果、实际结果用中文如实告诉用户，然后修复（修测试本身还是修被测试的代码，要看哪边才是错的）
