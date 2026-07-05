import { Link } from 'react-router-dom'

function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <span>SatyaCheck · सत्य जाँच — Bilingual fact-checking & phishing detection for Nepal</span>
        <nav className="footer-links">
          <Link to="/verify">Verify</Link>
          <Link to="/phishing">Phishing</Link>
          <Link to="/dataset">Dataset</Link>
        </nav>
      </div>
    </footer>
  )
}

export default Footer
