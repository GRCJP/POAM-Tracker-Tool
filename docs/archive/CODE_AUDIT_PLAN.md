# Code Cleanup & Audit Plan

## Objective
Clean up legacy code, ensure web application uses correct code paths, and maintain local GUI tool as reference.

## Phase 1: Identify Code Paths

### Web Application Flow
```
webapp/app.py (Flask API)
  ↓
core/original_processor.py (Main processing)
  ↓
core/poam_builder.py (POA&M creation)
  ↓
core/grouping_helpers.py (OS normalization, POC assignment)
  ↓
core/canon.py (Canonical key system)
  ↓
core/config.py (Configuration)
```

### Local GUI Tool (Reference Only)
```
gui_tool.py (Tkinter GUI)
  ↓
Uses same core/* modules
```

## Phase 2: Issues to Fix

### 1. Duplicate/Conflicting Functions
- [ ] Check for duplicate OS normalization logic
- [ ] Check for duplicate POC assignment logic
- [ ] Check for duplicate grouping logic
- [ ] Verify canonical key usage is consistent

### 2. Unused Imports
- [ ] Remove unused imports from all core modules
- [ ] Remove unused imports from webapp
- [ ] Remove unused imports from GUI tool

### 3. Dead Code
- [ ] Remove commented-out code blocks
- [ ] Remove unused functions
- [ ] Remove old processing methods

### 4. Configuration Consistency
- [ ] Verify config.py has all needed values
- [ ] Remove duplicate config definitions
- [ ] Ensure web app uses config.py values

### 5. Data Flow Issues
- [ ] Verify OS data flows correctly to POC assignment
- [ ] Verify asset details flow to summary JSON
- [ ] Verify severity counts work correctly

## Phase 3: Cleanup Tasks

### Priority 1: Critical Path (Web App)
1. Audit `core/original_processor.py`
2. Audit `core/poam_builder.py`
3. Audit `core/grouping_helpers.py`
4. Audit `webapp/app.py`

### Priority 2: Supporting Modules
5. Audit `core/canon.py`
6. Audit `core/config.py`
7. Audit `core/validators.py`

### Priority 3: Reference Code
8. Mark `gui_tool.py` as reference only
9. Document which functions are legacy

## Phase 4: Testing
- [ ] Test web upload → process → display
- [ ] Test POC assignment
- [ ] Test asset counts
- [ ] Test severity logic
- [ ] Test edit functionality
- [ ] Test export

## Starting Now...
