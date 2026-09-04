import { ProjectsWorkspace } from "@/components/projects-workspace";

export default function ProjectsPage() {
  return (
    <div className="page-stack">
      <div className="page-heading"><div><span className="eyebrow">Projects</span><h1>Generation history</h1><p>Keep source images, recipes, outputs and branches together.</p></div></div>
      <ProjectsWorkspace />
    </div>
  );
}
