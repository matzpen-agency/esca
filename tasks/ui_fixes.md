# UI Fixes

this is a list of miscelanious UI fixes required

## Dashboard
- the recent activity card has hard coded data instead of real data

## Project Page
- after entering the edit mode for the project, the input for the project name is a bit too close the the id bellow
- currently, the input is a bit bigger than the text, making the card to expand in the edit mode. please make sure there is enough space in the non-edit mode, so it wont have to expand in the edit mode.

## API Keys Page
- the "last used" column should actually show the last updated
- I wabt to be able to filter by project name - please extract the exisitng component from the pointer page, make it a shared component and use it in both pages.

## layout
- make sure the sidebar has a fixed height - currently it expands with the page and the bottom needs scroll to access. make sure the pages have their own scroll so we wont see empty space bellow the sidebar
- the breadcrambs in the header of the pages is not updating based on location. please make sure its a unified coponent and that it works correctly

## landing page
- please spice it up a bit: lets add shining light effects and animations here and there. make it look premium. it needs to look similar to the custom pointer we made - I want it to look like the esca of other fishes in the deep sea.
- please make sure the logo in the corner also has the gradient, I like the way it looks in the other pages - it should be its own component that is shared between the pages