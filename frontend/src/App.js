import logo from './logo.svg';
import './App.css';
import { BrowserRouter as Router, Route, Routes } from 'react-router-dom';
import Dashboard from './components/pages/Dashboard';
import Workspace from './components/pages/Workspace';
import Draw from './components/pages/Draw';
import Notification from './components/Notification';
import Erase from './components/pages/Erase';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/workspace" element={<Workspace />} />
        <Route path="/draw" element={<Draw />} />
        <Route path='/erase' element={<Erase />} />
      </Routes>
    </Router>
  );
  <Notification />
}

export default App;
