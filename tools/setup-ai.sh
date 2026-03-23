#!/bin/bash

echo "Setting up Claude Code AI environment..."

# Clean previous installs that no longer match the stack
rm -rf .claude/skills/senior-backend .claude/skills/senior-frontend \
       .claude/skills/code-reviewer .claude/agents/python-pro.md

# Templates from https://www.aitmpl.com/skills
# Installs skills into .claude/skills/
npx claude-code-templates@latest --skill=development/brainstorming --yes
npx claude-code-templates@latest --skill=development/senior-data-scientist --yes

# Playwright CLI https://github.com/microsoft/playwright-cli
npm install -g @playwright/cli@latest
playwright-cli install --skills

echo "All skills installed successfully!"
