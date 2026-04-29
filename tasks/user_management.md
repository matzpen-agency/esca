# adding usesrs

lets add users to our app!

## high level plan

- I want us to support SSO login. I want to be able to support keycloak openid connect with client and secret.
- I also want to be able to connect using google identity provider.
- I want to be able to enable and disable both methods from the env variables. 
- you can use a library to manage it if its cleaner.

## what users should be able to do

- each user can open projects or create api token for the projects. the api token should be bound to the project.
- the user can be either a reguler user or an administrator
- only administrators can view the admin page
- the users should be able to add and remove users from projects
- the projects should have 2 kind of roles - manger, developer or guest. the guest can only view, and the developer can view, edit and delete the items in the project. the manager is the only one that can delete the project itself. the developer and manager can add users, and only the manager can prompote a user to manager.

## what we should do

- make sure to validate the permissions of the user before using any action 
- make sure to make the UI adjustment - add a user management view for the project, make sure the admin area has a user list, and that the system admins can also add or remove people from projects
- add a login page. 
- add a landing page at / with general information about the app and links to the auth pages.

## UI pointers
- make sure to keep the UI in theme
- if there is too much in the same page, seperate it to multiple tabs

## tests
- please add unit tests in pytest for any change you do in the API
- make sure to add the ability to test the UI of the private routes. maybe with a test user?
