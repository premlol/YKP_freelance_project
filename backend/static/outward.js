// --- Initial setup on page load ---
document.addEventListener('DOMContentLoaded', () => {
    const dataEl = document.getElementById('server-data');
    const recordData = JSON.parse(dataEl.dataset.record || '{}');

    if (recordData && Object.keys(recordData).length > 0) {
        document.getElementById('date').value = recordData['Date'] || '';
        document.getElementById('dcNoInput').value = record_data['Outward DC #'] || '';

        initialPcs = parseInt(recordData['Outward PCs'] || 0);
        initialWeight = parseFloat(recordData['Outward Weight'] || 0.0);
        totalPieces = initialPcs;
        totalWeight = initialWeight;
        updateSummary();

        freezeTopInputs();
        document.getElementById("dc-section").style.display = 'flex';
        document.getElementById("input-section").style.display = 'block';
        addPieceInput();
    }
});

// --- Element References ---
const inputList = document.getElementById("input-list");
const totalPiecesEl = document.getElementById("totalPieces");
const totalWeightEl = document.getElementById("totalWeight");
const topInputs = document.querySelectorAll("#top-row input, #top-row select");
const submitBtn = document.getElementById('submit-button');
const printBtn = document.getElementById('print-button');

let totalPieces = 0;
let totalWeight = 0.0;
let initialPcs = 0;
let initialWeight = 0.0;

// --- Event Listeners ---

document.getElementById("design").addEventListener("change", () => {
    document.getElementById("dc-section").style.display = 'flex';
});

document.getElementById("dcNoInput").addEventListener("input", (event) => {
    const dcValue = event.target.value.trim();
    if (dcValue.length > 0) {
        document.getElementById("input-section").style.display = 'block';
        if (inputList.children.length === 0) {
            addPieceInput();
        }
    }
});

// The Save button now directly calls the saveData function
submitBtn.addEventListener('click', saveData);

// The new Print button calls the browser's print function
printBtn.addEventListener('click', () => {
    window.print();
});

// --- Core Functions ---

function addPieceInput() {
    const inputGroup = document.createElement("div");
    inputGroup.className = "input-group";

    const pieceInput = document.createElement("input");
    pieceInput.type = "number";
    pieceInput.placeholder = "No. of pieces";

    pieceInput.addEventListener("input", () => {
        updateTotalsFromCurrentInputs();
        if (!inputGroup.nextElementSibling) {
            addPieceInput();
        }
    });

    pieceInput.addEventListener("keydown", (event) => {
        if (event.key === "+") {
            event.preventDefault();
            addWeightInput(inputGroup);
        }
    });

    inputGroup.appendChild(pieceInput);
    inputList.appendChild(inputGroup);
}

function addWeightInput(group) {
    if (group.querySelector(".weight-input")) return;

    const weightInput = document.createElement("input");
    weightInput.type = "number";
    weightInput.placeholder = "Weight";
    weightInput.className = "weight-input";

    weightInput.addEventListener("input", () => {
        updateTotalsFromCurrentInputs();
    });

    weightInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
            event.preventDefault();
            updateTotalsFromCurrentInputs();
            const nextGroup = group.nextElementSibling;
            if (nextGroup) nextGroup.querySelector('input').focus();
        }
    });

    group.appendChild(weightInput);
    weightInput.focus();
}

function updateTotalsFromCurrentInputs() {
    let currentPieces = 0;
    let currentWeight = 0.0;

    document.querySelectorAll('.input-group').forEach(group => {
        const pieceInput = group.querySelector('input[placeholder="No. of pieces"]');
        const weightInput = group.querySelector('input[placeholder="Weight"]');
        if (pieceInput && pieceInput.value) currentPieces += parseInt(pieceInput.value);
        if (weightInput && weightInput.value) currentWeight += parseFloat(weightInput.value);
    });

    totalPieces = initialPcs + currentPieces;
    totalWeight = initialWeight + currentWeight;
    updateSummary();
}

function updateSummary() {
    totalPiecesEl.textContent = totalPieces;
    totalWeightEl.textContent = totalWeight.toFixed(2);
}

async function saveData() {
    // --- ADD THIS NEW VALIDATION BLOCK ---
    const outwardDcNumber = document.getElementById('dcNoInput').value.trim();
    if (!outwardDcNumber) {
        showMessage('Please enter a DC Number before saving.', 'error');
        return; // This stops the save from happening
    }
    updateTotalsFromCurrentInputs();

    const dataEl = document.getElementById('server-data');
    const recordData = JSON.parse(dataEl.dataset.record || '{}');

    const dataToSend = {
        slNo: recordData['Sl# No'] || null,
        date: document.getElementById('date').value,
        processorName: document.getElementById('processingname').value,
        itemDetails: document.getElementById('design').value,
        outwardDcNumber: document.getElementById('dcNoInput').value,
        totalPcs: totalPieces,
        totalWeight: totalWeight
    };

    try {
        const response = await fetch('/api/save-record', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(dataToSend)
        });

        const result = await response.json();
        if (response.ok) {
            showMessage(result.message, 'success');
            setTimeout(() => {
                window.location.href = `/outward?sl_no=${result.slNo}`;
            }, 2000);
        } else {
            throw new Error(result.message || 'Failed to save record.');
        }

    } catch (err) {
        showMessage(err.message, 'error');
    }
}

function showMessage(msg, type = 'success') {
    const messageBox = document.getElementById('message-box');
    messageBox.textContent = msg;
    messageBox.className = type === 'success' ? '' : 'error';
    messageBox.style.display = 'block';
    setTimeout(() => { messageBox.style.display = 'none'; }, 3000);
}

function freezeTopInputs() {
    topInputs.forEach(input => {
        input.disabled = true;
    });
}

// --- Logic for the "Add New" buttons ---
const addProcessorBtn = document.getElementById('addProcessorBtn');
const addDesignBtn = document.getElementById('addDesignBtn');
const processorSelect = document.getElementById('processingname');
const designSelect = document.getElementById('design');

addProcessorBtn.addEventListener('click', () => {
    const newProcessorName = prompt('Enter the new processor name:');
    if (newProcessorName && newProcessorName.trim() !== '') {
        addNewItem('processor', newProcessorName.trim(), processorSelect);
    }
});

addDesignBtn.addEventListener('click', () => {
    const newDesignName = prompt('Enter the new design name:');
    if (newDesignName && newDesignName.trim() !== '') {
        addNewItem('design', newDesignName.trim(), designSelect);
    }
});

async function addNewItem(itemType, itemName, dropdownElement) {
    try {
        const response = await fetch('/api/add_new', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ item_type: itemType, item_name: itemName })
        });

        const result = await response.json();

        if (result.success) {
            const newOption = document.createElement('option');
            newOption.value = result.newItem.value;
            newOption.textContent = result.newItem.text;
            
            dropdownElement.appendChild(newOption);
            dropdownElement.value = result.newItem.value;
            
            showMessage(result.message, 'success');
        } else {
            showMessage(result.message || 'An unknown error occurred.', 'error');
        }
    } catch (err) {
        console.error(`Error adding new ${itemType}:`, err);
        showMessage(`A network error occurred. Could not add new ${itemType}.`, 'error');
    }
}

// --- Search Functionality ---
const searchInput = document.getElementById('search-input');
const searchBtn = document.getElementById('search-btn');

searchBtn.addEventListener('click', () => {
    const slNo = searchInput.value;
    if (slNo) {
        window.location.href = `/outward?sl_no=${slNo}`;
    }
});

searchInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
        searchBtn.click();
    }
});