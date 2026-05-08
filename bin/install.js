#!/usr/bin/env node
/**
 * analytics-builder installer
 * Copies the skill into ~/.claude/skills/analytics-builder/
 * so Claude Code can find and use it.
 *
 * Usage:
 *   npx analytics-builder          # install
 *   npx analytics-builder --remove # uninstall
 */

const fs = require("fs");
const path = require("path");
const os = require("os");

const SKILL_NAME = "analytics-builder";
const DEST = path.join(os.homedir(), ".claude", "skills", SKILL_NAME);
const SRC = path.join(__dirname, "..");

function copyDir(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name === ".git") continue;
    const s = path.join(src, entry.name);
    const d = path.join(dest, entry.name);
    if (entry.isDirectory()) copyDir(s, d);
    else fs.copyFileSync(s, d);
  }
}

function remove() {
  if (!fs.existsSync(DEST)) {
    console.log(`analytics-builder is not installed at ${DEST}`);
    return;
  }
  fs.rmSync(DEST, { recursive: true, force: true });
  console.log(`Removed: ${DEST}`);
}

function install() {
  copyDir(SRC, DEST);
  console.log(`\nanalytics-builder installed to:\n  ${DEST}\n`);
  console.log("Restart Claude Code to activate the skill.");
  console.log("Then say: \"帮我的项目搭一个统计后台\" to get started.\n");
}

const arg = process.argv[2];
if (arg === "--remove" || arg === "remove" || arg === "uninstall") {
  remove();
} else {
  install();
}
