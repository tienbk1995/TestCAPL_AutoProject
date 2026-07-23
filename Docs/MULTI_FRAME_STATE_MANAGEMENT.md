# Multi-Frame Response State Management

## Overview

Environment variables have been successfully added to support persistent state tracking for ISO-TP multi-frame response handling in the DSM (Diagnostic Service Manager) library.

## Problem Solved

Previously, multi-frame response state was tracked using local variables, which meant:
- State was lost when returning from function calls
- No persistent tracking across asynchronous handlers
- Difficult to debug multi-frame reception issues
- Sequence validation and progress tracking were limited

**Solution**: Use persistent environment variables to track multi-frame state.

## Environment Variables Added

### 4 New Environment Variables in AutoMTDiag.dbc

| Variable | ID | Range | Purpose |
|----------|----|----|---------|
| `Env_DSMResponseLength_u32` | 13 | 0-4095 | Total expected response bytes from ISO-TP FF |
| `Env_DSMResponsesCopied_u32` | 14 | 0-4095 | Bytes received/copied so far |
| `Env_DSMNextSequenceNum_u32` | 15 | 0-15 | Next expected CF sequence number (0-15) |
| `Env_DSMFirstFrameDataBytes_u32` | 16 | 0-62 | Data bytes extracted from FF (6=CAN, 62=CAN-FD) |

## Implementation Layers

### 1. Environment Variable Layer (`core_lib_env_dsm.cin`)

Low-level getter/setter functions - **8 new functions added**:

```
envDSM_SetResponseLength()        → putValue(Env_DSMResponseLength_u32)
envDSM_GetResponseLength()        ← getValue(Env_DSMResponseLength_u32)
envDSM_SetResponsesCopied()       → putValue(Env_DSMResponsesCopied_u32)
envDSM_GetResponsesCopied()       ← getValue(Env_DSMResponsesCopied_u32)
envDSM_SetNextSequenceNum()       → putValue(Env_DSMNextSequenceNum_u32)
envDSM_GetNextSequenceNum()       ← getValue(Env_DSMNextSequenceNum_u32)
envDSM_SetFirstFrameDataBytes()   → putValue(Env_DSMFirstFrameDataBytes_u32)
envDSM_GetFirstFrameDataBytes()   ← getValue(Env_DSMFirstFrameDataBytes_u32)
```

Each function includes comprehensive documentation (30+ lines) explaining:
- ISO-TP concepts and multi-frame structure
- Parameter ranges and typical values
- Usage patterns and examples
- Integration points with frame handlers

### 2. Public API Layer (`core_lib_dsmInterface.cin`)

Public wrapper functions for application code - **8 new functions added**:

```
DSM_EnvSetResponseLength()        → envDSM_SetResponseLength()
DSM_EnvGetResponseLength()        ← envDSM_GetResponseLength()
DSM_EnvSetResponsesCopied()       → envDSM_SetResponsesCopied()
DSM_EnvGetResponsesCopied()       ← envDSM_GetResponsesCopied()
DSM_EnvSetNextSequenceNum()       → envDSM_SetNextSequenceNum()
DSM_EnvGetNextSequenceNum()       ← envDSM_GetNextSequenceNum()
DSM_EnvSetFirstFrameDataBytes()   → envDSM_SetFirstFrameDataBytes()
DSM_EnvGetFirstFrameDataBytes()   ← envDSM_GetFirstFrameDataBytes()
```

Each includes:
- Clear usage examples
- Documentation for multi-frame scenarios
- Reference to corresponding environment layer function

## Usage Pattern: Multi-Frame Reception

### First Frame Reception
```cpp
// In DSM_NODE_CAN_HandleFirstFrameResponse()
dword totalBytes = frameData >> 8;      // Extract 12-bit length
byte ffDataBytes = 6;                   // CAN FF carries 6 bytes

DSM_EnvSetResponseLength(totalBytes);
DSM_EnvSetResponsesCopied(ffDataBytes);
DSM_EnvSetNextSequenceNum(1);           // Expect CF with SN=1
DSM_EnvSetFirstFrameDataBytes(ffDataBytes);
```

### Consecutive Frame Reception
```cpp
// In DSM_NODE_CAN_HandleConsecutiveFrameResponse()
byte cfSN = frameData[0] & 0x0F;
dword expectedSN = DSM_EnvGetNextSequenceNum();

if (cfSN != expectedSN) {
    // Sequence mismatch - frame rejected
    return;
}

dword copiedSoFar = DSM_EnvGetResponsesCopied();
dword nextCopied = copiedSoFar + 7;  // CF carries 7 bytes in CAN

DSM_EnvSetResponsesCopied(nextCopied);
DSM_EnvSetNextSequenceNum((expectedSN + 1) % 16);  // Wrap at 16
```

### Completion Detection
```cpp
// In application loop
while (DSM_EnvGetResponsesCopied() < DSM_EnvGetResponseLength()) {
    // Wait for more frames
    waitForConsecutiveFrame();
}

// All data received
byte* response = DSM_EnvGetResponseBuffer();
```

## Multi-Frame Reception State Diagram

```
Request Sent
    ↓
[Wait for First Frame]
    ↓
First Frame Received
├─ ResponseLength = totalBytes
├─ ResponsesCopied = 6 (CAN)
├─ NextSequenceNum = 1
└─ FirstFrameDataBytes = 6

[Wait for Consecutive Frames]
    ↓
CF (SN=1) Received
├─ ResponsesCopied = 13
├─ NextSequenceNum = 2
└─ [Check: 13 < ResponseLength?]

CF (SN=2) Received
├─ ResponsesCopied = 20
├─ NextSequenceNum = 3
└─ [Check: 20 < ResponseLength?]

...

CF (SN=N) Received
├─ ResponsesCopied = ResponseLength
├─ NextSequenceNum = (N+1) % 16
└─ [Check: ResponsesCopied >= ResponseLength → Done!]

Complete Response Available
```

## Frame Processing State Queries

The environment variables enable diagnostic queries:

```cpp
// What's the total expected response size?
dword total = DSM_EnvGetResponseLength();

// How much data have we collected so far?
dword received = DSM_EnvGetResponsesCopied();

// What's the completion percentage?
word percentComplete = (received * 100) / total;

// How many frames are estimated remaining?
dword remaining = total - received;
dword cfCount = (remaining + 6) / 7;  // 7 bytes per CF

// What sequence number do we expect next?
dword nextSN = DSM_EnvGetNextSequenceNum();
```

## Integration Checklist

- ✅ Environment variables defined in AutoMTDiag.dbc
- ✅ Low-level wrapper functions in core_lib_env_dsm.cin
- ✅ Public API wrappers in core_lib_dsmInterface.cin
- ✅ Comprehensive documentation for all functions
- ⏳ Frame handlers updated to use state variables (ready for implementation)
- ⏳ Test cases for multi-frame state management (ready for creation)
- ⏳ Diagnostic logging of frame processing state (optional enhancement)

## Files Modified

1. **AutoMT/cust_lib/cust_database/cust_global_database/AutoMTDiag.dbc**
   - Added 4 environment variable definitions
   - Added descriptive comments for each variable

2. **AutoMT/core_asset/core_lib_env/core_lib_env_dsm.cin**
   - Added 8 environment variable wrapper functions
   - Comprehensive documentation for multi-frame concepts
   - Updated CONTAINS section in file header

3. **AutoMT/core_asset/core_library/core_library_dsm/core_lib_dsmInterface.cin**
   - Added 8 public API wrapper functions
   - New section: "MULTI-FRAME PROCESSING STATE APIs"
   - Usage examples and documentation

## Benefits

1. **Persistent State**: Multi-frame reception state survives function returns
2. **Asynchronous Support**: Handlers can work independently with shared state
3. **Sequence Validation**: Easy to detect and handle out-of-order frames
4. **Progress Tracking**: Application can monitor reception progress
5. **Debugging**: Diagnostic queries show frame-by-frame breakdown
6. **Compliance**: Full ISO-TP state management support

## Next Steps

1. **Integrate with Frame Handlers** - Update `DSM_NODE_CAN_HandleFirstFrameResponse()` and `DSM_NODE_CAN_HandleConsecutiveFrameResponse()` to use these environment variables
2. **Test Multi-Frame Reception** - Create test cases covering:
   - Single-frame responses (no state changes)
   - Multi-frame responses with varying total lengths
   - Sequence number validation
   - State persistence across multiple responses
3. **Add Diagnostic Logging** - Optional enhancement for debugging
4. **Document Usage Pattern** - Create guide for application developers using multi-frame DSM

## Environment Variable Structure

```
┌─ Env_DSMResponseLength_u32 [13]
│  └─ How many total bytes in this multi-frame response?
│
├─ Env_DSMResponsesCopied_u32 [14]
│  └─ How many bytes have we collected so far?
│
├─ Env_DSMNextSequenceNum_u32 [15]
│  └─ What sequence number do we expect in the next CF?
│
└─ Env_DSMFirstFrameDataBytes_u32 [16]
   └─ How many data bytes were in the FF?
```

All support ISO-TP multi-frame response reception and enable complete state management across the diagnostic service lifecycle.
