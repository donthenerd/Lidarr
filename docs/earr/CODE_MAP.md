# Earr Code Map

Quick reference for where to make changes.

## Core Identification Flow

### 1. Entry Point: DiskScanService.cs
**Path:** `src/NzbDrone.Core/MediaFiles/DiskScanService.cs`

```
Line 26:  Scan() signature - has addNewArtists parameter
Line 74:  Main Scan() method
Line 179-184: Creates ImportDecisionMakerConfig with AddNewArtists flag
Line 186: Calls _importDecisionMaker.GetImportDecisions()
```

### 2. Decision Making: ImportDecisionMaker.cs
**Path:** `src/NzbDrone.Core/MediaFiles/TrackImport/ImportDecisionMaker.cs`

Config class defines `AddNewArtists` property - this flows through to identification.

### 3. Identification: IdentificationService.cs
**Path:** `src/NzbDrone.Core/MediaFiles/TrackImport/Identification/IdentificationService.cs`

```
Key lines with AddNewArtists checks:
- Calls GetRemoteCandidates() when AddNewArtists=true AND no local matches
- This is where we'd add folder-based inference as a fallback
```

### 4. Candidate Lookup: CandidateService.cs
**Path:** `src/NzbDrone.Core/MediaFiles/TrackImport/Identification/CandidateService.cs`

```
Line 17:  GetRemoteCandidates() interface
Line 222: GetRemoteCandidates() implementation
Line 231-268: Search strategy:
  - First tries MBID from tags
  - Then acoustic fingerprints
  - Then artist/album name search

EARR TODO: Add GetCandidatesFromFolderStructure() method here
```

### 5. Artist Addition: ImportApprovedTracks.cs
**Path:** `src/NzbDrone.Core/MediaFiles/TrackImport/ImportApprovedTracks.cs`

```
Line 104: Calls EnsureArtistAdded()
Line 364-419: EnsureArtistAdded() method
Line 392: THE MONEY LINE - _addArtistService.AddArtist(artist, false)

This already works! Just needs to receive artists from identification.
```

### 6. Root Folder Trigger: RootFolderService.cs
**Path:** `src/NzbDrone.Core/RootFolders/RootFolderService.cs`

```
Line 113: Triggers scan with AddNewArtists=true when root folder added
```

## Data Models

### Artist Model
**Path:** `src/NzbDrone.Core/Music/Model/Artist.cs`

### Album Model
**Path:** `src/NzbDrone.Core/Music/Model/Album.cs`

### LocalTrack (scanned file)
**Path:** `src/NzbDrone.Core/Parser/Model/LocalTrack.cs`

### FileTrackInfo (parsed tags)
**Path:** `src/NzbDrone.Core/Parser/Model/ParsedTrackInfo.cs`

## MusicBrainz Integration

### Metadata Source
**Path:** `src/NzbDrone.Core/MetadataSource/`

Key file: `SkyHook/SkyHookProxy.cs` - this talks to LMD/MusicBrainz

## Frontend (React)

### Root Folder Settings
**Path:** `frontend/src/Settings/MediaManagement/RootFolder/`

Add UI toggle for "Existing Library Import Mode" here.

## Quick Test

To test changes:
```bash
cd src
dotnet build Lidarr.sln
dotnet run --project NzbDrone.Console
```

Or use Docker dev container in `.devcontainer/`
