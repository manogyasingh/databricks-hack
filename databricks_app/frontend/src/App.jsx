import { Routes, Route } from "react-router-dom";
import Navbar from "./components/layout/Navbar";
import FormFiller from "./components/form-filler/FormFiller";
import Analytics from "./components/analytics/Analytics";
import Help from "./components/help/Help";

export default function App() {
  return (
    <>
      <Navbar />
      <main className="page-body">
        <Routes>
          <Route path="/" element={<FormFiller />} />
          <Route path="/analytics" element={<Analytics />} />
          <Route path="/help" element={<Help />} />
        </Routes>
      </main>
    </>
  );
}
