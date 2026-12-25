import { useState } from "preact/hooks";

import { api, type Project } from "../api";
import { FormDialog } from "../components/Dialog";
import { Field } from "../components/Field";
import { useSubmit } from "../useSubmit";

interface DialogEvents {
  onDone: () => void;
  onClose: () => void;
}

/** Creates a project or, if one is given, edits it. */
export function ProjectDialog({ project, onDone, onClose }: DialogEvents & { project?: Project }) {
  const [name, setName] = useState(project?.name ?? "");
  const [address, setAddress] = useState(project?.redirect_uri ?? "");
  const form = useSubmit(async () => {
    const data = { name, redirect_uri: address.trim() };
    if (project) await api.updateProject(project.id, data);
    else await api.createProject(data);
    onDone();
  });
  const fields = form.error?.fields ?? {};

  return (
    <FormDialog
      {...form}
      title={project ? `Edit ${project.name}` : "New project"}
      submitLabel={project ? "Save" : "Add project"}
      onClose={onClose}
    >
      <Field
        label="Name"
        value={name}
        onValue={setName}
        error={fields.name}
        hint="Only admins see this."
        maxLength={50}
        required
      />
      <Field
        label="Callback address"
        value={address}
        onValue={setAddress}
        error={fields.redirect_uri}
        hint="For example https://app.example.com/callback. Must match exactly what the project sends."
        autocapitalize="none"
        spellcheck={false}
        class="mono"
        maxLength={500}
        required
      />
    </FormDialog>
  );
}

export function DeleteProjectDialog({
  project,
  onDone,
  onClose,
}: DialogEvents & { project: Project }) {
  const form = useSubmit(async () => {
    await api.deleteProject(project.id);
    onDone();
  });
  return (
    <FormDialog
      {...form}
      title={`Delete ${project.name}?`}
      submitLabel="Delete project"
      danger
      onClose={onClose}
    >
      <p>Its users can no longer sign in through this service. Their accounts stay.</p>
    </FormDialog>
  );
}
