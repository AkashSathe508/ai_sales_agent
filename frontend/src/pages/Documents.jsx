import React, { useState, useMemo, useRef, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  FolderGit2,
  Folder,
  FolderPlus,
  Search,
  FileText,
  Upload,
  Trash2,
  Edit3,
  Download,
  RefreshCw,
  Eye,
  Layers,
  CheckCircle2,
  Clock,
  FileArchive,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import {
  Drawer,
  DrawerContent,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";
import { documentService } from "@/services/documentService";
import { useToast } from "@/context/ToastContext";
import { useAuth } from "@/context/AuthContext";

export function Documents() {
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDelete = ["admin", "manager"].includes(
    (user?.role || "").toLowerCase(),
  );

  const fileInputRef = useRef(null);
  const zipInputRef = useRef(null);

  const [selectedFolderId, setSelectedFolderId] = useState("all");
  const [searchTerm, setSearchTerm] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState("name");

  const [newFolderName, setNewFolderName] = useState("");
  const [showNewFolderInput, setShowNewFolderInput] = useState(false);
  const [renamingFolderId, setRenamingFolderId] = useState(null);
  const [renameValue, setRenameValue] = useState("");

  const [uploadFolderTarget, setUploadFolderTarget] = useState("");
  const [uploadNewFolderName, setUploadNewFolderName] = useState("");
  const [dragOverFolderId, setDragOverFolderId] = useState(null);
  const [isDropzoneActive, setIsDropzoneActive] = useState(false);

  const [inspectedDoc, setInspectedDoc] = useState(null);
  const [previewDoc, setPreviewDoc] = useState(null);
  const [confirmDeleteTarget, setConfirmDeleteTarget] = useState(null);
  const hadProcessingDocsRef = useRef(false);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["knowledge-tree"],
    queryFn: () => documentService.getTree(),
    refetchInterval: (query) => {
      const folders = query.state.data?.folders || [];
      const hasProcessing = folders.some((f) =>
        (f.documents || []).some(
          (d) => d.status === "uploaded" || d.status === "processing",
        ),
      );
      return hasProcessing ? 1500 : false;
    },
  });

  const folders = useMemo(() => data?.folders || [], [data?.folders]);

  const allDocuments = useMemo(
    () => folders.flatMap((f) => f.documents || []),
    [folders],
  );

  const visibleDocuments = useMemo(() => {
    const base =
      selectedFolderId === "all" || searchTerm.trim()
        ? allDocuments
        : folders.find((f) => f.id === selectedFolderId)?.documents || [];

    return base
      .filter((d) => {
        const matchSearch =
          !searchTerm ||
          d.filename.toLowerCase().includes(searchTerm.toLowerCase()) ||
          (d.folder_name || "")
            .toLowerCase()
            .includes(searchTerm.toLowerCase());
        const matchType = typeFilter === "all" || d.doc_type === typeFilter;
        const matchStatus = statusFilter === "all" || d.status === statusFilter;
        return matchSearch && matchType && matchStatus;
      })
      .sort((a, b) => {
        if (sortBy === "size") return (b.size_bytes || 0) - (a.size_bytes || 0);
        if (sortBy === "date")
          return String(b.created_at || "").localeCompare(
            String(a.created_at || ""),
          );
        return a.filename.localeCompare(b.filename);
      });
  }, [
    allDocuments,
    folders,
    selectedFolderId,
    searchTerm,
    typeFilter,
    statusFilter,
    sortBy,
  ]);

  const { data: chunksData, isLoading: chunksLoading } = useQuery({
    queryKey: ["knowledge-chunks", inspectedDoc?.id],
    queryFn: () => documentService.getDocumentChunks(inspectedDoc.id),
    enabled: Boolean(inspectedDoc?.id),
  });

  const { data: contentData, isLoading: contentLoading } = useQuery({
    queryKey: ["knowledge-content", previewDoc?.id],
    queryFn: () => documentService.getDocumentContent(previewDoc.id),
    enabled: Boolean(previewDoc?.id),
  });

  useEffect(() => {
    if (!inspectedDoc && !previewDoc) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        setInspectedDoc(null);
        setPreviewDoc(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [inspectedDoc, previewDoc]);

  useEffect(() => {
    const hasProcessing = allDocuments.some(
      (d) => d.status === "uploaded" || d.status === "processing",
    );
    if (hadProcessingDocsRef.current && !hasProcessing) {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    }
    hadProcessingDocsRef.current = hasProcessing;
  }, [allDocuments, queryClient]);

  const createFolderMut = useMutation({
    mutationFn: (name) => documentService.createFolder({ name }),
    onSuccess: (res) => {
      setNewFolderName("");
      setShowNewFolderInput(false);
      if (res?.folder?.id) setSelectedFolderId(res.folder.id);
      queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      addToast(`Folder "${res?.folder?.name}" ready.`);
    },
    onError: (err) =>
      addToast(err.message || "Failed to create folder", "error"),
  });

  const renameFolderMut = useMutation({
    mutationFn: ({ id, name }) => documentService.renameFolder(id, name),
    onSuccess: () => {
      setRenamingFolderId(null);
      queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      addToast("Folder renamed.");
    },
    onError: (err) => addToast(err.message || "Rename failed", "error"),
  });

  const deleteFolderMut = useMutation({
    mutationFn: (id) => documentService.deleteFolder(id),
    onSuccess: () => {
      setSelectedFolderId("all");
      queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      addToast("Folder deleted.");
    },
    onError: (err) => addToast(err.message || "Delete folder failed", "error"),
  });

  const uploadMut = useMutation({
    mutationFn: ({ files, folderId, folderName }) =>
      documentService.uploadDocuments({ files, folderId, folderName }),
    onSuccess: async (res) => {
      setUploadNewFolderName("");
      await queryClient.cancelQueries({ queryKey: ["knowledge-tree"] });
      await queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast(`Uploaded ${res?.total || 1} document(s); indexing started.`);
    },
    onError: (err) => addToast(err.message || "Upload failed", "error"),
  });

  const zipMut = useMutation({
    mutationFn: (file) => documentService.importZip(file),
    onSuccess: async (res) => {
      await queryClient.cancelQueries({ queryKey: ["knowledge-tree"] });
      await queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast(
        `Imported ${res?.total || 0} document(s) from zip and synced Leads.`,
      );
    },
    onError: (err) => addToast(err.message || "Zip import failed", "error"),
  });

  const moveMut = useMutation({
    mutationFn: ({ docId, folderId }) =>
      documentService.moveDocument(docId, folderId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      addToast("Document moved.");
    },
    onError: (err) => addToast(err.message || "Move failed", "error"),
  });

  const reindexMut = useMutation({
    mutationFn: (docId) => documentService.reindexDocument(docId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      addToast("Reindex queued.");
    },
    onError: (err) => addToast(err.message || "Reindex failed", "error"),
  });

  const deleteDocMut = useMutation({
    mutationFn: (docId) => documentService.deleteDocument(docId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge-tree"] });
      addToast("Document deleted.");
    },
    onError: (err) => addToast(err.message || "Delete failed", "error"),
  });

  const handleFilesSelected = (fileList) => {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    const targetName = uploadNewFolderName.trim();
    const targetId = targetName
      ? undefined
      : uploadFolderTarget ||
        (selectedFolderId !== "all" ? selectedFolderId : undefined);

    uploadMut.mutate({
      files,
      folderId: targetId,
      folderName: targetName || undefined,
    });
  };

  const statusBadge = (status) => {
    if (status === "indexed")
      return (
        <Badge variant="success" className="text-[10px] gap-1">
          <CheckCircle2 className="h-3 w-3" />
          Indexed
        </Badge>
      );
    if (status === "failed")
      return (
        <Badge variant="destructive" className="text-[10px]">
          Failed
        </Badge>
      );
    return (
      <Badge variant="warning" className="text-[10px] gap-1">
        <Clock className="h-3 w-3 animate-spin" />
        {status}
      </Badge>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <FolderGit2 className="h-5 w-5 text-indigo-500" />
            Knowledge Base
          </h2>
          <p className="text-sm text-[color:var(--text-muted)] mt-1">
            Organize company-specific case studies, pricing guides, and
            technical docs into folders for targeted RAG retrieval.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".md,.txt,.pdf,.docx,.csv,.json"
            className="hidden"
            onChange={(e) => {
              handleFilesSelected(e.target.files);
              e.target.value = "";
            }}
          />
          <input
            ref={zipInputRef}
            type="file"
            accept=".zip"
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.[0]) zipMut.mutate(e.target.files[0]);
              e.target.value = "";
            }}
          />
          <Button
            size="sm"
            variant="outline"
            onClick={() => zipInputRef.current?.click()}
            disabled={zipMut.isPending}
            className="gap-1.5 text-xs"
          >
            <FileArchive className="h-3.5 w-3.5" />
            Import Zip
          </Button>
          <Button
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadMut.isPending}
            className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
          >
            <Upload className="h-3.5 w-3.5" />
            {uploadMut.isPending ? "Uploading..." : "Upload Documents"}
          </Button>
        </div>
      </div>

      {/* Upload Dropzone & Folder Picker */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDropzoneActive(true);
        }}
        onDragLeave={() => setIsDropzoneActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDropzoneActive(false);
          if (e.dataTransfer.files?.length)
            handleFilesSelected(e.dataTransfer.files);
        }}
        className={`rounded-xl border-2 border-dashed p-4 transition-colors ${
          isDropzoneActive
            ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/30"
            : "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50"
        }`}
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-sm">
          <div className="flex items-center gap-2.5 text-[color:var(--text-secondary)]">
            <Upload className="h-4 w-4 text-indigo-500 shrink-0" />
            <span>
              Drag &amp; drop{" "}
              <span className="font-medium">
                .md, .txt, .pdf, .docx, .csv, .json
              </span>{" "}
              files here (max 10 MB)
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label
              htmlFor="upload-folder-target"
              className="text-xs font-medium text-[color:var(--text-muted)]"
            >
              Upload to:
            </label>
            <Select
              id="upload-folder-target"
              aria-label="Target folder for upload"
              value={uploadFolderTarget}
              onChange={(e) => setUploadFolderTarget(e.target.value)}
              className="h-8 text-xs"
            >
              <option value="">
                {selectedFolderId !== "all"
                  ? "Current folder"
                  : "General (default)"}
              </option>
              {folders.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </Select>
            <Input
              aria-label="Or new company folder name"
              placeholder="Or new company folder (e.g. Tata)"
              value={uploadNewFolderName}
              onChange={(e) => setUploadNewFolderName(e.target.value)}
              className="h-8 w-full sm:w-52 text-xs"
            />
          </div>
        </div>
      </div>

      {error && (
        <Alert
          variant="danger"
          title="Unable to load knowledge base"
          action={
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              Retry
            </Button>
          }
        >
          {error.message}
        </Alert>
      )}

      {/* Two-Pane Layout: Folder Tree + Files Table */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Left Pane: Folder Tree */}
        <Card className="lg:col-span-1 h-fit">
          <CardContent className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Company Folders
              </span>
              <button
                type="button"
                onClick={() => setShowNewFolderInput((prev) => !prev)}
                aria-label="New folder"
                className="rounded p-1 text-indigo-600 transition-colors hover:bg-indigo-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-indigo-400 dark:hover:bg-indigo-950"
                title="New folder"
              >
                <FolderPlus className="h-4 w-4" />
              </button>
            </div>

            {showNewFolderInput && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (newFolderName.trim())
                    createFolderMut.mutate(newFolderName.trim());
                }}
                className="flex gap-1.5"
              >
                <Input
                  placeholder="Folder name..."
                  value={newFolderName}
                  onChange={(e) => setNewFolderName(e.target.value)}
                  className="h-8 text-xs"
                  autoFocus
                />
                <Button
                  type="submit"
                  size="xs"
                  className="bg-indigo-600 text-white"
                >
                  Add
                </Button>
              </form>
            )}

            <div className="space-y-1 text-xs">
              <button
                type="button"
                onClick={() => setSelectedFolderId("all")}
                className={`w-full flex items-center justify-between rounded-lg px-2.5 py-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                  selectedFolderId === "all"
                    ? "bg-indigo-50 text-indigo-700 font-semibold dark:bg-indigo-950/60 dark:text-indigo-300"
                    : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900"
                }`}
              >
                <span className="flex items-center gap-2">
                  <FolderGit2 className="h-4 w-4" />
                  All Documents
                </span>
                <Badge variant="outline" className="text-[10px]">
                  {allDocuments.length}
                </Badge>
              </button>

              {folders.map((folder) => {
                const active = selectedFolderId === folder.id;
                const isDragTarget = dragOverFolderId === folder.id;
                return (
                  <div
                    key={folder.id}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDragOverFolderId(folder.id);
                    }}
                    onDragLeave={() => setDragOverFolderId(null)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragOverFolderId(null);
                      const docId = e.dataTransfer.getData("text/plain");
                      if (docId) moveMut.mutate({ docId, folderId: folder.id });
                    }}
                    className={`group flex items-center justify-between rounded-lg px-2.5 py-2 transition-colors ${
                      isDragTarget
                        ? "ring-2 ring-indigo-500 bg-indigo-50 dark:bg-indigo-950"
                        : active
                          ? "bg-indigo-50 text-indigo-700 font-semibold dark:bg-indigo-950/60 dark:text-indigo-300"
                          : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900"
                    }`}
                  >
                    {renamingFolderId === folder.id ? (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          renameFolderMut.mutate({
                            id: folder.id,
                            name: renameValue,
                          });
                        }}
                        className="flex items-center gap-1 flex-1"
                      >
                        <Input
                          value={renameValue}
                          onChange={(e) => setRenameValue(e.target.value)}
                          className="h-7 text-xs"
                          autoFocus
                        />
                        <Button type="submit" size="xs">
                          OK
                        </Button>
                      </form>
                    ) : (
                      <>
                        <button
                          type="button"
                          onClick={() => setSelectedFolderId(folder.id)}
                          className="flex items-center gap-2 flex-1 min-w-0 text-left"
                        >
                          <Folder className="h-4 w-4 shrink-0 text-indigo-500" />
                          <span className="truncate">{folder.name}</span>
                        </button>
                        <div className="flex items-center gap-1">
                          <Badge variant="outline" className="text-[10px]">
                            {folder.document_count}
                          </Badge>
                          <button
                            type="button"
                            aria-label={`Rename ${folder.name}`}
                            onClick={() => {
                              setRenamingFolderId(folder.id);
                              setRenameValue(folder.name);
                            }}
                            className="rounded opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100 p-1 text-slate-400 transition-opacity hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:text-slate-200"
                          >
                            <Edit3 className="h-3 w-3" />
                          </button>
                          {canDelete && folder.slug !== "general" && (
                            <button
                              type="button"
                              aria-label={`Delete ${folder.name}`}
                              onClick={() =>
                                setConfirmDeleteTarget({
                                  kind: "folder",
                                  id: folder.id,
                                  name: folder.name,
                                })
                              }
                              className="rounded opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100 p-1 text-slate-400 transition-opacity hover:text-rose-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          )}
                        </div>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        {/* Right Pane: Search, Filters, Files Table */}
        <div className="lg:col-span-3 space-y-4">
          <Card>
            <CardContent className="p-3.5 flex flex-wrap items-center gap-2.5 text-sm">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 pointer-events-none" />
                <Input
                  aria-label="Search folders or files"
                  placeholder="Search folders or files..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="pl-9"
                />
              </div>
              <Select
                aria-label="Filter by type"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
              >
                <option value="all">All Types</option>
                <option value="md">Markdown</option>
                <option value="pdf">PDF</option>
                <option value="docx">DOCX</option>
                <option value="txt">TXT</option>
                <option value="csv">CSV</option>
                <option value="json">JSON</option>
              </Select>
              <Select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="all">All Statuses</option>
                <option value="indexed">Indexed</option>
                <option value="processing">Processing</option>
                <option value="failed">Failed</option>
              </Select>
              <Select
                aria-label="Sort documents"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
              >
                <option value="name">Sort: Name</option>
                <option value="size">Sort: Size</option>
                <option value="date">Sort: Date</option>
              </Select>
            </CardContent>
          </Card>

          <Card className="overflow-hidden">
            {isLoading ? (
              <div className="p-6 space-y-3">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : visibleDocuments.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No documents in this view"
                description="Upload company case studies, pricing guides, or technical documentation to index them for RAG retrieval."
                actionLabel="Upload documents"
                onAction={() => fileInputRef.current?.click()}
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="whitespace-nowrap">
                      Document
                    </TableHead>
                    <TableHead className="whitespace-nowrap">Folder</TableHead>
                    <TableHead className="whitespace-nowrap">Size</TableHead>
                    <TableHead className="whitespace-nowrap">Chunks</TableHead>
                    <TableHead className="whitespace-nowrap">Status</TableHead>
                    <TableHead className="whitespace-nowrap text-right">
                      Actions
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {visibleDocuments.map((doc) => (
                    <TableRow
                      key={doc.id}
                      draggable
                      onDragStart={(e) =>
                        e.dataTransfer.setData("text/plain", doc.id)
                      }
                    >
                      <TableCell className="font-semibold text-[color:var(--text-primary)]">
                        <div className="flex items-center gap-2">
                          <FileText className="h-4 w-4 text-indigo-500 shrink-0" />
                          <span className="truncate max-w-[200px]">
                            {doc.filename}
                          </span>
                          {doc.version > 1 && (
                            <Badge variant="outline" className="text-[11px]">
                              v{doc.version}
                            </Badge>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className="text-[color:var(--text-secondary)]">
                        <Badge variant="secondary" className="text-[11px]">
                          {doc.folder_name || "General"}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono tabular-nums whitespace-nowrap text-[color:var(--text-secondary)]">
                        {doc.size_bytes} B
                      </TableCell>
                      <TableCell className="font-mono tabular-nums whitespace-nowrap text-[color:var(--text-secondary)]">
                        {doc.chunk_count}
                      </TableCell>
                      <TableCell
                        className="whitespace-nowrap"
                        title={doc.error || ""}
                      >
                        {statusBadge(doc.status)}
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            size="xs"
                            variant="ghost"
                            aria-label={`Preview ${doc.filename}`}
                            onClick={() => setPreviewDoc(doc)}
                            title="Preview content"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="xs"
                            variant="outline"
                            onClick={() => setInspectedDoc(doc)}
                            className="gap-1"
                          >
                            <Layers className="h-3 w-3" />
                            Chunks
                          </Button>
                          <Button
                            size="xs"
                            variant="ghost"
                            aria-label={`Download ${doc.filename}`}
                            onClick={() =>
                              documentService.downloadDocument(
                                doc.id,
                                doc.filename,
                              )
                            }
                            title="Download"
                          >
                            <Download className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="xs"
                            variant="ghost"
                            aria-label={`Reindex ${doc.filename}`}
                            onClick={() => reindexMut.mutate(doc.id)}
                            title="Reindex"
                          >
                            <RefreshCw className="h-3.5 w-3.5" />
                          </Button>
                          {canDelete && (
                            <Button
                              size="xs"
                              variant="ghost"
                              aria-label={`Delete ${doc.filename}`}
                              onClick={() =>
                                setConfirmDeleteTarget({
                                  kind: "doc",
                                  id: doc.id,
                                  name: doc.filename,
                                })
                              }
                              title="Delete document"
                              className="text-rose-600 hover:text-rose-700"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Card>
        </div>
      </div>

      {/* Inspect Chunks Drawer (Focus-trapped Radix Drawer) */}
      <Drawer
        open={Boolean(inspectedDoc)}
        onOpenChange={(open) => {
          if (!open) setInspectedDoc(null);
        }}
      >
        <DrawerContent
          side="right"
          aria-label={
            inspectedDoc
              ? `Chunks for ${inspectedDoc.filename}`
              : "Chunk viewer"
          }
          className="max-w-xl"
        >
          <DrawerHeader>
            <div className="flex items-center gap-2 min-w-0 pr-6">
              <Layers className="h-4 w-4 text-indigo-500 shrink-0" />
              <DrawerTitle className="truncate">
                {inspectedDoc?.filename}
              </DrawerTitle>
              <Badge variant="outline" className="text-xs">
                {chunksData?.total ?? 0} chunks
              </Badge>
            </div>
          </DrawerHeader>
          <div className="flex-1 overflow-y-auto pt-4 space-y-3 text-sm">
            {chunksLoading ? (
              <Skeleton className="h-24 w-full" />
            ) : (
              (chunksData?.chunks || []).map((chunk) => (
                <div
                  key={chunk.chunk_id}
                  className="rounded-lg border border-[color:var(--border-subtle)] p-3.5 space-y-1.5 bg-slate-50/50 dark:bg-slate-900/40"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                      {chunk.section || `Chunk ${chunk.chunk_index + 1}`}
                    </span>
                    <span className="text-xs font-mono text-[color:var(--text-muted)]">
                      {chunk.char_count} chars
                    </span>
                  </div>
                  <p className="text-[color:var(--text-secondary)] whitespace-pre-wrap leading-relaxed">
                    {chunk.content}
                  </p>
                </div>
              ))
            )}
          </div>
        </DrawerContent>
      </Drawer>

      {/* Preview Drawer (Focus-trapped Radix Drawer) */}
      <Drawer
        open={Boolean(previewDoc)}
        onOpenChange={(open) => {
          if (!open) setPreviewDoc(null);
        }}
      >
        <DrawerContent
          side="right"
          aria-label={
            previewDoc ? `Preview ${previewDoc.filename}` : "Document preview"
          }
          className="max-w-xl"
        >
          <DrawerHeader>
            <DrawerTitle className="truncate pr-6">
              {previewDoc?.filename}
            </DrawerTitle>
          </DrawerHeader>
          <div className="flex-1 overflow-y-auto pt-4 text-sm whitespace-pre-wrap text-[color:var(--text-secondary)] leading-relaxed">
            {contentLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : (
              contentData?.content || ""
            )}
          </div>
        </DrawerContent>
      </Drawer>

      {/* Confirm Delete Dialog */}
      <Dialog
        open={Boolean(confirmDeleteTarget)}
        onOpenChange={(open) => {
          if (!open) setConfirmDeleteTarget(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              Delete{" "}
              {confirmDeleteTarget?.kind === "folder" ? "folder" : "document"}?
            </DialogTitle>
            <DialogDescription>
              {confirmDeleteTarget?.kind === "folder"
                ? `This will permanently delete folder "${confirmDeleteTarget.name}" and all documents inside it.`
                : `This will permanently delete "${confirmDeleteTarget?.name}" and remove its indexed chunks.`}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setConfirmDeleteTarget(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={deleteDocMut.isPending || deleteFolderMut.isPending}
              onClick={() => {
                if (!confirmDeleteTarget) return;
                if (confirmDeleteTarget.kind === "folder") {
                  deleteFolderMut.mutate(confirmDeleteTarget.id);
                } else {
                  deleteDocMut.mutate(confirmDeleteTarget.id);
                }
                setConfirmDeleteTarget(null);
              }}
            >
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default Documents;
