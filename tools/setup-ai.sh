#!/bin/bash

echo "Setting up Claude Code AI environment..."

# Templates from https://www.aitmpl.com/skills
# Installs skills and agents into .claude/skills/ and .claude/agents/

# Skills
npx claude-code-templates@latest --skill=development/code-reviewer --yes
npx claude-code-templates@latest --skill=development/senior-data-scientist --yes
npx claude-code-templates@latest --skill=development/senior-backend --yes
npx claude-code-templates@latest --skill=development/brainstorming --yes
npx claude-code-templates@latest --skill=development/senior-frontend --yes

# Agents
npx claude-code-templates@latest --agent=programming-languages/python-pro --yes

# Playwright CLI https://github.com/microsoft/playwright-cli
npm install -g @playwright/cli@latest
playwright-cli install --skills

echo "All skills and agents installed successfully!"
