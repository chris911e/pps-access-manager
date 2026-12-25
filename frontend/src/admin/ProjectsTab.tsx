import { useState } from "preact/hooks";

import { api, type Project } from "../api";
import { CopyButton } from "../components/CopyButton";
import { ErrorMessage } from "../components/Dialog";
import { plural } from "../format";
import { DeleteProjectDialog, ProjectDialog } from "./ProjectDialogs";
import { useLoad } from "./useLoad";

type Open = { dialog: "create" } | { dialog: "edit" | "delete"; project: Project } | null;

export function ProjectsTab() {
  const [open, setOpen] = useState<Open>(null);
  const { data, error, reload } = useLoad(api.listProjects, []);
  const onClose = () => setOpen(null);

  function onDone() {
    setOpen(null);
    reload();
  }

  return (
    <>
      <div class="toolbar">
        <p class="muted">After signing in, users are only ever sent to these addresses.</p>
        <button class="primary" onClick={() => setOpen({ dialog: "create" })}>
          New project
        </button>
      </div>
      <ErrorMessage error={error} />
      {data && (
        <section class="box">
          <header>{plural(data.length, "project")}</header>
          <table>
            <thead class="visually-hidden">
              <tr>
                <th>Project</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.map((project) => (
                <tr key={project.id}>
                  <td class="main">
                    <strong>{project.name}</strong>
                    <span class="muted mono" title={project.redirect_uri}>
                      {project.redirect_uri}
                    </span>
                    <span class="muted mono">client_id: {project.id}</span>
                  </td>
                  <td class="buttons">
                    <CopyButton
                      value={project.id}
                      label="Copy ID"
                      description={`Copy client ID of ${project.name}`}
                    />
                    <button
                      aria-label={`Edit ${project.name}`}
                      onClick={() => setOpen({ dialog: "edit", project })}
                    >
                      Edit
                    </button>
                    <button
                      class="danger"
                      aria-label={`Delete ${project.name}`}
                      onClick={() => setOpen({ dialog: "delete", project })}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.length === 0 && (
            <p class="empty muted">No projects yet. Add one to let it use this login.</p>
          )}
        </section>
      )}
      {open?.dialog === "create" && <ProjectDialog onDone={onDone} onClose={onClose} />}
      {open?.dialog === "edit" && (
        <ProjectDialog project={open.project} onDone={onDone} onClose={onClose} />
      )}
      {open?.dialog === "delete" && (
        <DeleteProjectDialog project={open.project} onDone={onDone} onClose={onClose} />
      )}
    </>
  );
}
