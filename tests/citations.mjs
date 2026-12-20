// Run with node tests/citations.mjs from the repository root.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';
for(const file of ['codex/cn-quick-tray/tray.html','antigravity/quick-commands/server/ui/index.html']){
 const text=readFileSync(file,'utf8');
 const extract=vm.runInNewContext('('+text.slice(text.indexOf('function lexExtract('),text.indexOf('function lexOpenCites('))+')');
 const rows=extract('《示例规则》第十条、第十一条\n（2025）示01民初123号\n《示例规则》第十条');
 assert.equal(rows.length,3);
 assert.equal(rows[0].count,2);
 assert.equal(rows[0].lines.join(','),'1,3');
 assert.equal(rows[2].kind,'案号');
 assert.equal(extract('《示例》第一条第一款和《示例》第一条第二款').length,2);
 assert.equal(extract('《示例》第１２条及《示例》第12条')[0].count,2);
 assert.equal(extract('普通文本及无书名的第一条').length,0);
 assert.equal(extract('（2024）最高法民申123号')[0].kind,'案号');
}
console.log('Citation checks passed');
