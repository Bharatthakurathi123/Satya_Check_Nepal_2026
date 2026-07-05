const languageMap = {
  NEPALI: { label: 'नेपाली', className: 'lang-nepali' },
  ENGLISH: { label: 'English', className: 'lang-english' },
  ROMAN_NEPALI: { label: 'Roman Nepali', className: 'lang-roman' },
  MIXED: { label: 'Mixed / मिश्रित', className: 'lang-mixed' },
}

function LanguageBadge({ language }) {
  const config = languageMap[language] || { label: language || 'Unknown', className: 'lang-mixed' }
  return <span className={`language-badge ${config.className}`}>{config.label}</span>
}

export default LanguageBadge
