/** For hospital software: send a picture, get the answer; take a saved case away as FHIR. */
import { Link } from "react-router";
import { ApiKeys } from "../components/ApiKeys";
import { Card, PageHeader } from "../components/ui";
import { t } from "../i18n";
import { isDemo, useAuth } from "../lib/auth";

const code = (text: string) => (
  <pre dir="ltr" tabIndex={0} className="min-h-11 overflow-x-auto rounded-lg bg-raised p-3 font-mono text-xs">
    {text}
  </pre>
);

export default function Api() {
  const { session } = useAuth();
  const origin = window.location.origin;
  return (
    <>
      <PageHeader title={t("Hospital API")} subtitle={t("Let your own software, such as a picture archive, ask for the second opinion.")} />
      <div className="space-y-4">
        <Card title={t("Check one picture")} hint={t("The picture is the body of the request, PNG or JPEG. Use skin in place of breast for a skin spot photo.")}>
          {code(`curl ${origin}/api/v1/analyse/breast \\
  -H "Authorization: Bearer YOUR_KEY" -H "Content-Type: image/png" \\
  --data-binary @scan.png`)}
        </Card>
        <Card title={t("A saved case as a FHIR report")} hint={t("A preliminary DiagnosticReport in words, ready for a hospital record system. Needs a signed-in session, not a key.")}>
          {code(`GET ${origin}/api/v1/cases/{id}/fhir`)}
        </Card>
        <Card title={t("Privacy")}>
          <p className="text-sm">{t("A picture sent to the API is read in memory and is neither stored nor written to logs. For pictures that must not leave your building, run the server yourself.")}</p>
        </Card>
        {!session || isDemo(session) ? (
          <p className="text-sm">
            <Link to="/register" className="font-medium text-brand underline">
              {t("Create an account")}
            </Link>{" "}
            {t("to make a key for your software.")}
          </p>
        ) : (
          <ApiKeys />
        )}
      </div>
    </>
  );
}
