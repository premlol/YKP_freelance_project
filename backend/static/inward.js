// static/inward.js

document.addEventListener('DOMContentLoaded', () => {

    flatpickr("#date", {
        dateFormat: "Y-m-d", // The format sent to your Python backend (e.g., 2025-07-30)
        altInput: true,      // Creates a separate, user-friendly visible input
        altFormat: "F j, Y", // The format the user sees (e.g., July 30, 2025)
    });

    // --- Element References ---
    const findDcsBtn = document.getElementById('findDcsBtn');
    const inwardForm = document.getElementById('inwardForm');
    const entrySection = document.getElementById('entrySection');
    const saveBtn = document.getElementById('saveBtn');
    const statusMessage = document.getElementById('statusMessage');
    const dcNumberSelect = document.getElementById('dcNumber');
    const inwardDataGroup = document.getElementById('inwardDataGroup');
    const originalOutwardPcsDisplay = document.getElementById('originalOutwardPcsDisplay'); // NEW
    const originalOutwardWeightDisplay = document.getElementById('originalOutwardWeightDisplay'); // NEW
    const balancePcsDisplay = document.getElementById('balancePcsDisplay'); // Renamed
    const balanceWeightDisplay = document.getElementById('balanceWeightDisplay'); // Renamed
    const outwardWeightDisplay = document.getElementById('outwardWeightDisplay');

    

    // This cache is an efficient way to store the data from the server
    // to avoid making extra API calls.
    let recordsCache = {};

    // --- Event Listener for "Find DC Numbers" button ---
    findDcsBtn.addEventListener('click', async () => {
        const processorName = document.getElementById('processorName').value;
        const designNo = document.getElementById('designNo').value;

        if (!processorName || !designNo) {
            showMessage('Please select a processor and a design.', 'error');
            return;
        }

        try {
            const url = `/api/get_matching_dcs?processorName=${encodeURIComponent(processorName)}&designNo=${encodeURIComponent(designNo)}`;
            const response = await fetch(url);

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error || `Server returned an error: ${response.statusText}`);
            }

            const records = await response.json();
            console.log('Records received from server:', records);
            
            dcNumberSelect.innerHTML = ''; 
            recordsCache = {};

            if (records && records.length > 0) {
                const defaultOption = document.createElement('option');
                defaultOption.value = '';
                defaultOption.textContent = '-- Select a DC Number --';
                dcNumberSelect.appendChild(defaultOption);

                for (const record of records) {
                    console.log('Processing record:', record);
                    if (record && record.sl_no && record.dc_number) { 
                        recordsCache[record.sl_no] = record;
                        const option = document.createElement('option');
                        option.value = record.sl_no;
                        option.textContent = record.dc_number;
                        dcNumberSelect.appendChild(option);
                    } else {
                        console.warn('Skipping invalid record:', record);
                    }
                }

                entrySection.classList.remove('hidden');
                outwardDetails.classList.add('hidden');
                showMessage(`${records.length} matching record(s) found. Please select one.`, 'success');
            } else {
                showMessage('No matching records found for the selected criteria.', 'error');
                entrySection.classList.add('hidden');
            }

        } catch (error) {
            console.error('Error fetching records:', error);
            showMessage(`Error fetching records: ${error.message}`, 'error');
        }
    });
    
    // --- Event Listener for when a DC Number is selected from the dropdown ---
    dcNumberSelect.addEventListener('change', () => {
        const selectedSlNo = dcNumberSelect.value;

        if (selectedSlNo) {
            const details = recordsCache[selectedSlNo];

            if (details) {
                // Populate new elements for Original Outward values
                originalOutwardPcsDisplay.textContent = details.outward_pcs;
                originalOutwardWeightDisplay.textContent = details.outward_weight;

                // Populate elements for Balance values
                balancePcsDisplay.textContent = details.balance_pcs;
                balanceWeightDisplay.textContent = details.balance_weight;

                outwardDetails.classList.remove('hidden');
                inwardDataGroup.classList.remove('hidden');
                saveBtn.classList.remove('hidden');
            } else {
                showMessage('Could not find details for the selected record in the cache.', 'error');
                inwardDataGroup.classList.add('hidden');
                saveBtn.classList.add('hidden');
                outwardDetails.classList.add('hidden');
                // Reset all display elements
                originalOutwardPcsDisplay.textContent = '--';
                originalOutwardWeightDisplay.textContent = '--';
                balancePcsDisplay.textContent = '--';
                balanceWeightDisplay.textContent = '--';
            }
        } else {
            inwardDataGroup.classList.add('hidden');
            saveBtn.classList.add('hidden');
            outwardDetails.classList.add('hidden');
            outwardPcsDisplay.textContent = '--';
            outwardWeightDisplay.textContent = '--';
        }
    });

    // --- Event Listener for the final form submission ---
// In static/inward.js

// --- Event Listener for the final form submission ---
inwardForm.addEventListener('submit', async (event) => {
    event.preventDefault(); // Prevent the browser from reloading the page
    
    // This formData object is updated to include the 'inwardDate'
    // It gets the value from the input with id="date" at the top of your page.
    const formData = {
        sl_no: dcNumberSelect.value,
        inwardDate: document.getElementById('date').value, // Get value from the date input
        inwardPieces: document.getElementById('inwardPieces').value,
        inwardWeight: document.getElementById('inwardWeight').value
    };

    // Simple validation to ensure a date is selected
    if (!formData.inwardDate) {
        showMessage('Please select a date at the top of the page.', 'error');
        return;
    }
    if (!formData.sl_no || !formData.inwardPieces) {
        showMessage('Please select a DC Number and enter inward pieces.', 'error');
        return;
    }

    try {
        const response = await fetch('/api/save_inward', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(formData)
        });
        const result = await response.json();
        
        if (result.success) {
            showMessage(result.message, 'success');
            // After successful inward save, re-run the DC search to refresh balances
            // We need to trigger the findDcsBtn click, then programmatically select the same DC again
            // to update the displayed details.
            
            // Store the currently selected processor, design, and DC
            const currentProcessor = document.getElementById('processorName').value;
            const currentDesign = document.getElementById('designNo').value;
            const currentSlNo = dcNumberSelect.value;

            // Trigger the find DCS button click
            // Using await here to ensure the data is fetched and recordsCache is updated
            await findDcsBtn.click();

            // After the cache is refreshed, try to re-select the DC to update details
            // Use a small timeout to ensure the DOM update from findDcsBtn.click() has happened
            setTimeout(() => {
                dcNumberSelect.value = currentSlNo; // Re-select the option
                // Manually trigger the 'change' event to update the display
                const event = new Event('change');
                dcNumberSelect.dispatchEvent(event);
            }, 100); // Short delay to allow DOM to settle after previous async op

        } else {
            showMessage(result.message || 'An unknown error occurred.', 'error');
        }
    } catch (error) {
        console.error('Error submitting form:', error);
        showMessage('A network error occurred while saving. See console for details.', 'error');
    }
});

    // --- Helper function to display status messages to the user ---
    function showMessage(message, type) {
        statusMessage.textContent = message;
        statusMessage.className = `status-message ${type}`;
        statusMessage.classList.remove('hidden');
    }
});