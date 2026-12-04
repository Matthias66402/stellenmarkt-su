import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
// Schriften und Tailwind lokal gebündelt statt von Google Fonts bzw. dem
// Tailwind-CDN geladen: keine Übermittlung der Besucher-IP an Dritte (DSGVO),
// strenge Content-Security-Policy möglich.
import '@fontsource/plus-jakarta-sans/400.css'
import '@fontsource/plus-jakarta-sans/500.css'
import '@fontsource/plus-jakarta-sans/600.css'
import '@fontsource/plus-jakarta-sans/700.css'
import '@fontsource/sora/600.css'
import '@fontsource/sora/700.css'
import './tailwind.css'
import App from './App.jsx'
import HomePage from './pages/HomePage.jsx'
import JobsPage from './pages/JobsPage.jsx'
import JobEditPage from './pages/JobEditPage.jsx'
import CustomersPage from './pages/CustomersPage.jsx'
import CustomerEditPage from './pages/CustomerEditPage.jsx'
import UsersPage from './pages/UsersPage.jsx'
import ReviewsPage from './pages/ReviewsPage.jsx'
import JobReportsPage from './pages/JobReportsPage.jsx'
import AiLogsPage from './pages/AiLogsPage.jsx'
import OperatorInstructionsPage from './pages/OperatorInstructionsPage.jsx'
import UserEditPage from './pages/UserEditPage.jsx'
import ToolResumePage from './pages/ToolResumePage.jsx'
import ToolJobofferPage from './pages/ToolJobofferPage.jsx'
import MyResumesPage from './pages/MyResumesPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import { ImprintPage, PrivacyPage } from './pages/LegalPages.jsx'

ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
        <BrowserRouter>
            <Routes>
                <Route path="/" element={<App />}>
                    <Route index element={<HomePage />} />
                    <Route path="jobs" element={<JobsPage />} />
                    <Route path="jobs/:jobId/edit" element={<JobEditPage />} />
                    <Route path="customers" element={<CustomersPage />} />
                    <Route
                        path="customers/:customerId/edit"
                        element={<CustomerEditPage />}
                    />
                    <Route path="users" element={<UsersPage />} />
                    <Route path="reviews" element={<ReviewsPage />} />
                    <Route path="reports" element={<JobReportsPage />} />
                    <Route path="ai-logs" element={<AiLogsPage />} />
                    <Route
                        path="users/:userId/edit"
                        element={<UserEditPage />}
                    />
                    <Route path="tools/resume" element={<ToolResumePage />} />
                    <Route
                        path="tools/joboffer"
                        element={<ToolJobofferPage />}
                    />
                    <Route path="resumes" element={<MyResumesPage />} />
                    <Route path="profile" element={<UserEditPage />} />
                    <Route path="login" element={<LoginPage />} />
                    <Route path="register" element={<RegisterPage />} />
                    <Route path="impressum" element={<ImprintPage />} />
                    <Route path="datenschutz" element={<PrivacyPage />} />
                    <Route path="ki-anleitung" element={<OperatorInstructionsPage />} />
                </Route>
            </Routes>
        </BrowserRouter>
    </React.StrictMode>,
)
