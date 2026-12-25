/** File endings of the languages Eve writes most; others are saved as text. */
const EXTENSIONS = {
  bash: 'sh', c: 'c', cpp: 'cpp', 'c++': 'cpp', csharp: 'cs', 'c#': 'cs', css: 'css', csv: 'csv', go: 'go',
  html: 'html', java: 'java', javascript: 'js', js: 'js', json: 'json', jsx: 'jsx', kotlin: 'kt', markdown: 'md',
  php: 'php', powershell: 'ps1', py: 'py', python: 'py', r: 'r', ruby: 'rb', rust: 'rs', shell: 'sh', sh: 'sh',
  sql: 'sql', svg: 'svg', swift: 'swift', ts: 'ts', tsx: 'tsx', typescript: 'ts', xml: 'xml', yaml: 'yaml', yml: 'yml',
}

/** "Budget" in Python becomes "Budget.py"; a title that is a file name already stays as it is. */
export function codeFileName(title, language) {
  const name = title.replace(/[\\/:*?"<>|\s]+/g, ' ').trim() || 'code'
  const extension = EXTENSIONS[language] ?? 'txt'
  return name.toLowerCase().endsWith(`.${extension}`) ? name : `${name}.${extension}`
}
