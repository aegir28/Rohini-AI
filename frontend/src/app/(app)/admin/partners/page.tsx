"use client";

import { PageHeader } from "@/components/layout/page-header";
import { PartnersConsole } from "@/components/admin/partners-console";

/** /admin/partners: the owner approves clinics and doctors and sees what needs a look. */
export default function AdminPartnersPage() {
  return (
    <>
      <PageHeader title="Clinics and doctors" />
      <PartnersConsole />
    </>
  );
}
