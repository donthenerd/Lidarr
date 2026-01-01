# Earr: Filesystem-First Music Library Import

## Problem Statement

Lidarr's import flow is metadata-driven: you must add artists to the database before it will recognize files belonging to them. This creates a chicken-and-egg problem for users with existing curated libraries.

**Current Lidarr flow:**
1. User adds artist via search
2. Lidarr creates artist folder
3. Files are matched to known artists

**Desired flow (Earr):**
1. User points to existing library
2. Earr scans files, reads tags/folder names
3. Earr adds artists TO the database FROM the filesystem
4. Files are automatically matched

## Key Discovery

The infrastructure already exists! When adding a root folder, Lidarr calls:

```csharp
// src/NzbDrone.Core/RootFolders/RootFolderService.cs:113
new RescanFoldersCommand(..., FilterFilesType.None, addNewArtists: true, null)
```

The full flow when `AddNewArtists=true`:
1. `DiskScanService.Scan()` - reads all audio files
2. `ImportDecisionMaker` - groups files by album
3. `IdentificationService` - matches to MusicBrainz via `GetRemoteCandidates()`
4. `ImportApprovedTracks.EnsureArtistAdded()` - **ADDS ARTIST TO DB**

## Why It Doesn't Work Well

The identification step (`CandidateService.GetRemoteCandidates()`) requires:
- MBIDs embedded in file tags, OR
- Exact artist/album name matches to MusicBrainz, OR
- Acoustic fingerprint matches (slow)

For curated libraries with varied tagging, this often fails to find confident matches.

## Proposed Changes

### 1. Folder-Based Artist Inference

Location: `src/NzbDrone.Core/MediaFiles/TrackImport/Identification/CandidateService.cs`

Add method to infer artist from folder structure:
```csharp
public List<CandidateAlbumRelease> GetCandidatesFromFolderStructure(LocalAlbumRelease localAlbumRelease)
{
    // Extract artist name from path: /music/Artist Name/Album Name/
    // Search MusicBrainz with fuzzy matching
    // Return candidates even at lower confidence
}
```

### 2. Aggressive Matching Mode

Location: `src/NzbDrone.Core/MediaFiles/TrackImport/ImportDecisionMakerConfig.cs`

Add configuration option:
```csharp
public bool TrustFilesystem { get; set; } = false;
// When true: lower confidence thresholds, prefer folder names over tags
```

### 3. UI Toggle for Library Import Mode

Location: `frontend/src/Settings/MediaManagement/`

Add toggle: "Existing Library Import Mode"
- Enables aggressive matching
- Lowers rejection thresholds
- Trusts folder structure

### 4. Batch Artist Creation

Location: `src/NzbDrone.Core/Music/Services/AddArtistService.cs`

Optimize for bulk imports - add transactional batching for 1000s of artists.

## Key Files to Modify

| File | Purpose |
|------|---------|
| `CandidateService.cs` | Add folder-based inference |
| `IdentificationService.cs` | Lower confidence thresholds in import mode |
| `ImportDecisionMakerConfig.cs` | Add TrustFilesystem option |
| `DiskScanService.cs` | Wire up new config options |
| `RootFolderService.cs` | Pass import mode to scan command |

## Testing

Use Henry's 4.4TB music library:
- 123,648 FLAC files
- 3,736 artist folders
- Well-organized: `/music/Artist Name/Album Name/tracks.flac`
- Local MusicBrainz mirror available at `lmd:5001`

## References

- Original Lidarr: https://github.com/Lidarr/Lidarr
- Fork: https://github.com/donthenerd/Lidarr
- Branch: `earr-filesystem-first`
