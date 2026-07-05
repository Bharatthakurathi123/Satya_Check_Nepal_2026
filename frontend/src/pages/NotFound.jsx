import { Link } from 'react-router-dom'

function NotFound() {
  return (
    <div className="notfound">
      <h1>404</h1>
      <p>That page doesn’t exist.</p>
      <Link to="/" className="primary-button">Back to home</Link>
    </div>
  )
}

export default NotFound
