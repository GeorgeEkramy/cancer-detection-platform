import { lazy, type ReactNode, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router";
import { seesAdmin, useAuth } from "./lib/auth";
import { Layout } from "./components/Layout";
import { NotFound } from "./components/feedback";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import { t, useLanguage } from "./i18n";

// Pages load on demand so the first screen stays small.
const Check = lazy(() => import("./pages/Check"));
const Worklist = lazy(() => import("./pages/Worklist"));
const PatientFile = lazy(() => import("./pages/PatientFile"));
const Survival = lazy(() => import("./pages/Survival"));
const Cancers = lazy(() => import("./pages/Cancers"));
const Signs = lazy(() => import("./pages/Signs"));
const ScanFolders = lazy(() => import("./pages/ScanFolders"));
const Api = lazy(() => import("./pages/Api"));
const About = lazy(() => import("./pages/About"));
const Admin = lazy(() => import("./pages/Admin"));
const Account = lazy(() => import("./pages/Account"));

export default function App() {
  const { session, restoring } = useAuth();
  useLanguage(); // every page renders again when it changes

  if (restoring) return <Loading label={t("Restoring your session")} />;
  // The patient file, the catalogue and the results need no account; a picture sent to the server does.
  const account = (page: ReactNode) => (session ? page : <Login />);

  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={account(<Check />)} />
          {(["login", "register", "reset"] as const).map((mode) => (
            <Route key={mode} path={mode} element={session ? <Navigate to="/" replace /> : <Login key={mode} start={mode} />} />
          ))}
          <Route path="worklist" element={account(<Worklist />)} />
          <Route path="patient-file" element={<PatientFile />} />
          <Route path="scan-folders" element={<ScanFolders />} />
          <Route path="survival" element={account(<Survival />)} />
          <Route path="cancers" element={<Cancers />} />
          <Route path="signs" element={<Signs />} />
          <Route path="developers" element={<Api />} />
          <Route path="account" element={account(<Account />)} />
          {/* The server enforces the role; this only hides a page that would fail. */}
          <Route path="admin" element={account(seesAdmin(session) ? <Admin /> : <NotFound />)} />
          <Route path="about" element={<About />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
