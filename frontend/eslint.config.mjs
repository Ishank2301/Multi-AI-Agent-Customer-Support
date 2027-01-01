export default [{
  files: ['{pages,services}/**/*.{js,jsx}'],
  languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
  rules: { 'no-dupe-keys': 'error', 'no-const-assign': 'error', 'no-unreachable': 'error', 'no-dupe-args':'error' }
}];
