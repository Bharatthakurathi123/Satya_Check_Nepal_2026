import { Route, Routes } from 'react-router-dom'
import AppShell from './components/layout/AppShell'
import ProtectedRoute from './components/ProtectedRoute'
import AdminRoute from './components/AdminRoute'
import Home from './pages/Home'
import Verify from './pages/Verify'
import Phishing from './pages/Phishing'
import Dataset from './pages/Dataset'
import Login from './pages/Login'
import Register from './pages/Register'
import History from './pages/History'
import HistoryDetail from './pages/HistoryDetail'
import Account from './pages/Account'
import Admin from './pages/Admin'
import NotFound from './pages/NotFound'
import './App.css'

function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Home />} />
        <Route path="/verify" element={<Verify />} />
        <Route path="/phishing" element={<Phishing />} />
        <Route path="/dataset" element={<Dataset />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route element={<ProtectedRoute />}>
          <Route path="/history" element={<History />} />
          <Route path="/history/:type/:id" element={<HistoryDetail />} />
          <Route path="/account" element={<Account />} />
        </Route>

        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<Admin />} />
        </Route>

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

export default App
