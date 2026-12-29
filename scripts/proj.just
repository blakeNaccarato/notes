#* Settings
set unstable
set working-directory :=\
  '..'

#* Imports
import 'common.just'

#* Shells
set shell :=\
  ['pwsh', '-NonInteractive', '-NoProfile', '-CommandWithArgs']
set script-interpreter :=\
  ['pwsh', '-NonInteractive', '-NoProfile']

#* 📒 Notes

notes :=\
  pre + sp + uvr + sp + quote(env("PROJECT_NAME"))

notes_pipeline :=\
  uvr + sp + quote(env("PROJECT_NAME") + '-pipeline')

# 📒 [DEFAULT] Run notes preamble
[group('📒 Notes')]
default:
  {{pre}} $Env:PATH

# 📒 Run notes pipeline
[group('📒 Notes')]
notes-pipeline *args='--help':
  {{notes_pipeline}} {{args}}

# 📒 Generate Toggl package
[script, group('📒 Notes')]
generate-toggl arg='':
  {{script_pre}}
  $Level = '{{arg}}' -eq '--verbose' ? 'INFO' : 'WARN'
  $Env:JAVA_TOOL_OPTIONS = "-Dlogback.configurationFile=packages/toggl/logback.xml  -Dlog.level=$Level"
  (npx openapi-generator-cli generate --openapitools 'packages/toggl/openapitools.json' 2>&1) -replace '^\[.*?\.json\]\s*', '' |
    Set-Content -Path 'logs/toggl-generate.log'

# 📒 Run NPM build
[group('📒 Notes')]
npm-build:
  npm install
  npx tsc

# 📒 Run NPM watcher
[group('📒 Notes')]
npm-watch:
  npx tsc-watch --pretty

# 📒 Run tests when Python sources or tests change
[group('📒 Notes')]
watch-src-and-tests:
  uv run watchfiles --ignore-permission-denied --filter python \
    'pwsh {{j}} tool-pytest-fast' 'src' 'tests'

# 📒 Format Typescript template sources
[group('📒 Notes')]
format-templates:
  {{format_templates}}

# 📒 Recompile TypeScript template sources when they change
[group('📒 Notes')]
watch-templates:
  Start-Sleep 5
  {{format_templates}}
  {{pre}} uv run watchfiles --ignore-permission-denied --target-type 'command' \
    'pwsh ./scripts/Watch-TemplateScripts.ps1' '{{compiled_templates}}'

# 📒 Show the directed acyclic graph (DAG) of the DVC pipeline
[group('📒 Notes')]
dvc-dag:
  {{pre}} (iuv dvc dag --md) -Replace 'mermaid', '{mermaid}' | Set-Content 'docs/_static/dag.md'
  markdownlint-cli2 'docs/_static/dag.md'

format_templates :=\
  pre + sp + '(' \
    + 'Get-ChildItem' \
    + sp + compiled_templates \
    + sp + '-Filter *.js' \
  + ')' \
  + sp + '|' + sp + './scripts/Format-TemplateScript.ps1' + ';' \
  + sp + 'Copy-Item -Force' + sp + compiled_templates + sp + vault

formatted_templates :=\
  vault + '/' + '_templater-scripts'

vault :=\
  if path_exists('data/local/vaults/personal')==true { 'data/local/vaults/personal' } else { empty } \
  || 'data/local/vaults/personal-local'

compiled_templates :=\
  'dist/_templater-scripts'

#* 📒 Vault

vault_to_proj :=\
  '../../../../'
vault_pre :=\
  '.' + sp + vault_to_proj + '/j.ps1' + ';' + sp \
  + '.' + sp + vault_to_proj + '/scripts/notes.ps1'

# 📒 Test vault
[no-cd, script, group('📒 Vault')]
vault:
  {{vault_pre}}
  Start-PythonProcess watch-5b7151 notes.watch

# 📒 Copy URI
[no-cd, script, group('📒 Vault')]
copy-uri vault_path note_path selection:
  {{vault_pre}}
  Get-ObsidianUri {{vault_path}} {{note_path}} {{selection}}

# 📒 Generate report
[no-cd, script, group('📒 Vault')]
generate-report path:
  {{vault_pre}}
  ConvertTo-ReportObsidian {{path}}

# 📒 Generate review
[no-cd, script, group('📒 Vault')]
generate-review path:
  {{vault_pre}}
  ConvertTo-ReviewObsidian {{path}}

# 📒 Open source
[no-cd, script, group('📒 Vault')]
open-source title:
  {{vault_pre}}
  Get-SourceFromObsidian {{title}}

# 📒 Preview
[no-cd, script, group('📒 Vault')]
preview path:
  {{notes}}.preview {{path}}

# 📒 Start watch
[no-cd, script, group('📒 Vault')]
start-watch:
  {{vault_pre}}
  Start-PythonProcess watch-5b7151 notes.watch
