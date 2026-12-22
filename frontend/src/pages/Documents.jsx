import React, { useState, useMemo, useRef, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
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
  X,
  AlertCircle,
  CheckCircle2,
  Clock,
  FileArchive,
} from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { documentService } from '@/services/documentService';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';

export function Documents() {
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDelete = ['admin', 'manager'].includes((user?.role || '').toLowerCase());

  const fileInputRef = useRef(null);
  const zipInputRef = useRef(null);

  const [selectedFolderId, setSelectedFolderId] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [typeFilter, setTypeFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortBy, setSortBy] = useState('name');

  const [newFolderName, setNewFolderName] = useState('');
  const [showNewFolderInput, setShowNewFolderInput] = useState(false);
  const [renamingFolderId, setRenamingFolderId] = useState(null);
  const [renameValue, setRenameValue] = useState('');

  const [uploadFolderTarget, setUploadFolderTarget] = useState('');
  const [uploadNewFolderName, setUploadNewFolderName] = useState('');
  const [dragOverFolderId, setDragOverFolderId] = useState(null);
  const [isDropzoneActive, setIsDropzoneActive] = useState(false);

  const [inspectedDoc, setInspectedDoc] = useState(null);
  const [previewDoc, setPreviewDoc] = useState(null);
  const hadProcessingDocsRef = useRef(false);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['knowledge-tree'],
    queryFn: () => documentService.getTree(),
    refetchInterval: (query) => {
      const folders = query.state.data?.folders || [];
      const hasProcessing = folders.some((f) =>
        (f.documents || []).some((d) => d.status === 'uploaded' || d.status === 'processing')
      );
      return hasProcessing ? 1500 : false;
    },
  });

  const folders = useMemo(() => data?.folders || [], [data?.folders]);

  const allDocuments = useMemo(() => folders.flatMap((f) => f.documents || []), [folders]);

  const visibleDocuments = useMemo(() => {
    const base =
      selectedFolderId === 'all' || searchTerm.trim()
        ? allDocuments
        : folders.find((f) => f.id === selectedFolderId)?.documents || [];

    return base
      .filter((d) => {
        const matchSearch =
          !searchTerm ||
          d.filename.toLowerCase().includes(searchTerm.toLowerCase()) ||
          (d.folder_name || '').toLowerCase().includes(searchTerm.toLowerCase());
        const matchType = typeFilter === 'all' || d.doc_type === typeFilter;
        const matchStatus = statusFilter === 'all' || d.status === statusFilter;
        return matchSearch && matchType && matchStatus;
      })
      .sort((a, b) => {
        if (sortBy === 'size') return (b.size_bytes || 0) - (a.size_bytes || 0);
        if (sortBy === 'date')
          return String(b.created_at || '').localeCompare(String(a.created_at || ''));
        return a.filename.localeCompare(b.filename);
      });
  }, [allDocuments, folders, selectedFolderId, searchTerm, typeFilter, statusFilter, sortBy]);

  const { data: chunksData, isLoading: chunksLoading } = useQuery({
    queryKey: ['knowledge-chunks', inspectedDoc?.id],
    queryFn: () => documentService.getDocumentChunks(inspectedDoc.id),
    enabled: Boolean(inspectedDoc?.id),
  });

  const { data: contentData, isLoading: contentLoading } = useQuery({
    queryKey: ['knowledge-content', previewDoc?.id],
    queryFn: () => documentService.getDocumentContent(previewDoc.id),
    enabled: Boolean(previewDoc?.id),
  });

  useEffect(() => {
    if (!inspectedDoc && !previewDoc) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setInspectedDoc(null);
        setPreviewDoc(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [inspectedDoc, previewDoc]);

  useEffect(() => {
    const hasProcessing = allDocuments.some(
      (d) => d.status === 'uploaded' || d.status === 'processing'
    );
    if (hadProcessingDocsRef.current && !hasProcessing) {
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    }
    hadProcessingDocsRef.current = hasProcessing;
  }, [allDocuments, queryClient]);

  const createFolderMut = useMutation({
    mutationFn: (name) => documentService.createFolder({ name }),
    onSuccess: (res) => {
      setNewFolderName('');
      setShowNewFolderInput(false);
      if (res?.folder?.id) setSelectedFolderId(res.folder.id);
      queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      addToast(`Folder "${res?.folder?.name}" ready.`);
    },
    onError: (err) => addToast(err.message || 'Failed to create folder', 'error'),
  });

  const renameFolderMut = useMutation({
    mutationFn: ({ id, name }) => documentService.renameFolder(id, name),
    onSuccess: () => {
      setRenamingFolderId(null);
      queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      addToast('Folder renamed.');
    },
    onError: (err) => addToast(err.message || 'Rename failed', 'error'),
  });

  const deleteFolderMut = useMutation({
    mutationFn: (id) => documentService.deleteFolder(id),
    onSuccess: () => {
      setSelectedFolderId('all');
      queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      addToast('Folder deleted.');
    },
    onError: (err) => addToast(err.message || 'Delete folder failed', 'error'),
  });

  const uploadMut = useMutation({
    mutationFn: ({ files, folderId, folderName }) =>
      documentService.uploadDocuments({ files, folderId, folderName }),
    onSuccess: async (res) => {
      setUploadNewFolderName('');
      await queryClient.cancelQueries({ queryKey: ['knowledge-tree'] });
      await queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      addToast(`Uploaded ${res?.total || 1} document(s); indexing started.`);
    },
    onError: (err) => addToast(err.message || 'Upload failed', 'error'),
  });

  const zipMut = useMutation({
    mutationFn: (file) => documentService.importZip(file),
    onSuccess: async (res) => {
      await queryClient.cancelQueries({ queryKey: ['knowledge-tree'] });
      await queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      addToast(`Imported ${res?.total || 0} document(s) from zip and synced Leads.`);
    },
    onError: (err) => addToast(err.message || 'Zip import failed', 'error'),
  });

  const moveMut = useMutation({
    mutationFn: ({ docId, folderId }) => documentService.moveDocument(docId, folderId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      addToast('Document moved.');
    },
    onError: (err) => addToast(err.message || 'Move failed', 'error'),
  });

  const reindexMut = useMutation({
    mutationFn: (docId) => documentService.reindexDocument(docId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      addToast('Reindex queued.');
    },
    onError: (err) => addToast(err.message || 'Reindex failed', 'error'),
  });

  const deleteDocMut = useMutation({
    mutationFn: (docId) => documentService.deleteDocument(docId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['knowledge-tree'] });
      addToast('Document deleted.');
    },
    onError: (err) => addToast(err.message || 'Delete failed', 'error'),
  });

  const handleFilesSelected = (fileList) => {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    const targetName = uploadNewFolderName.trim();
    const targetId = targetName
      ? undefined
      : uploadFolderTarget || (selectedFolderId !== 'all' ? selectedFolderId : undefined);

    uploadMut.mutate({
      files,
      folderId: targetId,
      folderName: targetName || undefined,
    });
  };

  const statusBadge = (status) => {
    if (status === 'indexed')
      return (
        <Badge variant="success" className="text-[10px] gap-1">
          <CheckCircle2 className="h-3 w-3" />
          Indexed
        </Badge>
      );
    if (status === 'failed')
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
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Organize company-specific case studies, pricing guides, and technical docs into folders
            for targeted RAG retrieval.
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
              e.target.value = '';
            }}
          />
          <input
            ref={zipInputRef}
            type="file"
            accept=".zip"
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.[0]) zipMut.mutate(e.target.files[0]);
              e.target.value = '';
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
            {uploadMut.isPending ? 'Uploading...' : 'Upload Documents'}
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
          if (e.dataTransfer.files?.length) handleFilesSelected(e.dataTransfer.files);
        }}
        className={`rounded-xl border-2 border-dashed p-4 transition-colors ${
          isDropzoneActive
            ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/30'
            : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50'
        }`}
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5 text-slate-600 dark:text-slate-300">
            <Upload className="h-4 w-4 text-indigo-500 shrink-0" />
            <span>
              Drag &amp; drop{' '}
              <span className="font-medium">.md, .txt, .pdf, .docx, .csv, .json</span> files here
              (max 10 MB)
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-slate-400">Upload to:</span>
            <select
              aria-label="Target folder for upload"
              value={uploadFolderTarget}
              onChange={(e) => setUploadFolderTarget(e.target.value)}
              className="h-8 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200 dark:focus-visible:border-indigo-400"
            >
              <option value="">
                {selectedFolderId !== 'all' ? 'Current folder' : 'General (default)'}
              </option>
              {folders.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
            <Input
              placeholder="Or new company folder (e.g. Tata)"
              value={uploadNewFolderName}
              onChange={(e) => setUploadNewFolderName(e.target.value)}
              className="h-8 w-full sm:w-52 text-xs"
            />
          </div>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>Unable to load knowledge base: {error.message}</span>
          </div>
          <Button size="xs" variant="outline" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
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
                  if (newFolderName.trim()) createFolderMut.mutate(newFolderName.trim());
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
                <Button type="submit" size="xs" className="bg-indigo-600 text-white">
                  Add
                </Button>
              </form>
            )}

            <div className="space-y-1 text-xs">
              <button
                type="button"
                onClick={() => setSelectedFolderId('all')}
                className={`w-full flex items-center justify-between rounded-lg px-2.5 py-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                  selectedFolderId === 'all'
                    ? 'bg-indigo-50 text-indigo-700 font-semibold dark:bg-indigo-950/60 dark:text-indigo-300'
                    : 'text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900'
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
                      const docId = e.dataTransfer.getData('text/plain');
                      if (docId) moveMut.mutate({ docId, folderId: folder.id });
                    }}
                    className={`group flex items-center justify-between rounded-lg px-2.5 py-2 transition-colors ${
                      isDragTarget
                        ? 'ring-2 ring-indigo-500 bg-indigo-50 dark:bg-indigo-950'
                        : active
                          ? 'bg-indigo-50 text-indigo-700 font-semibold dark:bg-indigo-950/60 dark:text-indigo-300'
                          : 'text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900'
                    }`}
                  >
                    {renamingFolderId === folder.id ? (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          renameFolderMut.mutate({ id: folder.id, name: renameValue });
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
                          {canDelete && folder.slug !== 'general' && (
                            <button
                              type="button"
                              aria-label={`Delete ${folder.name}`}
                              onClick={() => deleteFolderMut.mutate(folder.id)}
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
            <CardContent className="p-3.5 flex flex-wrap items-center gap-2.5 text-xs">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 pointer-events-none" />
                <Input
                  placeholder="Search folders or files..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="pl-9 h-9 text-xs"
                />
              </div>
              <select
                aria-label="Filter by type"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200 dark:focus-visible:border-indigo-400"
              >
                <option value="all">All Types</option>
                <option value="md">Markdown</option>
                <option value="pdf">PDF</option>
                <option value="docx">DOCX</option>
                <option value="txt">TXT</option>
                <option value="csv">CSV</option>
                <option value="json">JSON</option>
              </select>
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200 dark:focus-visible:border-indigo-400"
              >
                <option value="all">All Statuses</option>
                <option value="indexed">Indexed</option>
                <option value="processing">Processing</option>
                <option value="failed">Failed</option>
              </select>
              <select
                aria-label="Sort documents"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200 dark:focus-visible:border-indigo-400"
              >
                <option value="name">Sort: Name</option>
                <option value="size">Sort: Size</option>
                <option value="date">Sort: Date</option>
              </select>
            </CardContent>
          </Card>

          <Card className="overflow-hidden">
            {isLoading ? (
              <div className="p-6 space-y-3">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
                      <th className="p-3.5 font-semibold whitespace-nowrap">Document</th>
                      <th className="p-3.5 font-semibold whitespace-nowrap">Folder</th>
                      <th className="p-3.5 font-semibold whitespace-nowrap">Size</th>
                      <th className="p-3.5 font-semibold whitespace-nowrap">Chunks</th>
                      <th className="p-3.5 font-semibold whitespace-nowrap">Status</th>
                      <th className="p-3.5 font-semibold whitespace-nowrap text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {visibleDocuments.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="p-8 text-center text-slate-500">
                          <div className="space-y-2">
                            <p>No documents in this view.</p>
                            <Button
                              size="xs"
                              variant="outline"
                              onClick={() => fileInputRef.current?.click()}
                            >
                              Upload documents
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ) : (
                      visibleDocuments.map((doc) => (
                        <tr
                          key={doc.id}
                          draggable
                          onDragStart={(e) => e.dataTransfer.setData('text/plain', doc.id)}
                          className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40 transition-colors"
                        >
                          <td className="p-3.5 font-semibold text-slate-900 dark:text-slate-100">
                            <div className="flex items-center gap-2">
                              <FileText className="h-4 w-4 text-indigo-500 shrink-0" />
                              <span className="truncate max-w-[200px]">{doc.filename}</span>
                              {doc.version > 1 && (
                                <Badge variant="outline" className="text-[10px]">
                                  v{doc.version}
                                </Badge>
                              )}
                            </div>
                          </td>
                          <td className="p-3.5 text-slate-600 dark:text-slate-400">
                            <Badge variant="secondary" className="text-[10px]">
                              {doc.folder_name || 'General'}
                            </Badge>
                          </td>
                          <td className="p-3.5 font-mono tabular-nums whitespace-nowrap text-slate-600 dark:text-slate-400">
                            {doc.size_bytes} B
                          </td>
                          <td className="p-3.5 font-mono tabular-nums whitespace-nowrap text-slate-700 dark:text-slate-300">
                            {doc.chunk_count}
                          </td>
                          <td className="p-3.5 whitespace-nowrap" title={doc.error || ''}>
                            {statusBadge(doc.status)}
                          </td>
                          <td className="p-3.5 text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button
                                size="xs"
                                variant="ghost"
                                onClick={() => setPreviewDoc(doc)}
                                title="Preview content"
                              >
                                <Eye className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                size="xs"
                                variant="outline"
                                onClick={() => setInspectedDoc(doc)}
                                className="gap-1 text-[11px]"
                              >
                                <Layers className="h-3 w-3" />
                                Chunks
                              </Button>
                              <Button
                                size="xs"
                                variant="ghost"
                                onClick={() =>
                                  documentService.downloadDocument(doc.id, doc.filename)
                                }
                                title="Download"
                              >
                                <Download className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                size="xs"
                                variant="ghost"
                                onClick={() => reindexMut.mutate(doc.id)}
                                title="Reindex"
                              >
                                <RefreshCw className="h-3.5 w-3.5" />
                              </Button>
                              {canDelete && (
                                <Button
                                  size="xs"
                                  variant="ghost"
                                  onClick={() => deleteDocMut.mutate(doc.id)}
                                  title="Delete document"
                                  className="text-rose-600 hover:text-rose-700"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </Button>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      </div>

      {/* Inspect Chunks Drawer */}
      {inspectedDoc && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-sm">
          <div
            role="dialog"
            aria-modal="true"
            aria-label={`Chunks for ${inspectedDoc.filename}`}
            className="w-full max-w-xl bg-white dark:bg-slate-950 border-l border-slate-200 dark:border-slate-800 h-full flex flex-col shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 p-4">
              <div className="flex items-center gap-2 min-w-0">
                <Layers className="h-4 w-4 text-indigo-500 shrink-0" />
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                  {inspectedDoc.filename}
                </h3>
                <Badge variant="outline" className="text-[10px]">
                  {chunksData?.total ?? 0} chunks
                </Badge>
              </div>
              <button
                type="button"
                onClick={() => setInspectedDoc(null)}
                aria-label="Close chunk viewer"
                className="rounded-md p-1 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:bg-slate-900 dark:hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3 text-xs">
              {chunksLoading ? (
                <Skeleton className="h-24 w-full" />
              ) : (
                (chunksData?.chunks || []).map((chunk) => (
                  <div
                    key={chunk.chunk_id}
                    className="rounded-lg border border-slate-200 dark:border-slate-800 p-3.5 space-y-1.5 bg-slate-50/50 dark:bg-slate-900/40"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                        {chunk.section || `Chunk ${chunk.chunk_index + 1}`}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400">
                        {chunk.char_count} chars
                      </span>
                    </div>
                    <p className="text-slate-700 dark:text-slate-300 whitespace-pre-wrap leading-relaxed">
                      {chunk.content}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Preview Drawer */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-sm">
          <div
            role="dialog"
            aria-modal="true"
            aria-label={`Preview ${previewDoc.filename}`}
            className="w-full max-w-xl bg-white dark:bg-slate-950 border-l border-slate-200 dark:border-slate-800 h-full flex flex-col shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 p-4">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                {previewDoc.filename}
              </h3>
              <button
                type="button"
                onClick={() => setPreviewDoc(null)}
                aria-label="Close preview"
                className="rounded-md p-1 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:bg-slate-900 dark:hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 text-xs whitespace-pre-wrap text-slate-700 dark:text-slate-300 leading-relaxed">
              {contentLoading ? <Skeleton className="h-40 w-full" /> : contentData?.content || ''}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Documents;
